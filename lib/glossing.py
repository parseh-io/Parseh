#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE ONE SEAM the pages and the glossing option call (docs/glossing.md "The seam", sections E and G).

    glossing.gloss_units(code, gloss, units, ...)      # the glossing option: glossland.region's units in,
                                                       # each chunk's kana, tr, voc, en and evidence out
    glossing.choose_at(code, gloss, sentence, span)    # a vocabulary tool: one WordChoice

HOW A SENTENCE IS GLOSSED.  The sentence is read whole, once: the analyzer where its level is here, the units and
their endings (glossunits, glossendings), the sound line with the chunks' spans (glosssound).  Each unit that is not a
grammar word gets its senses from the compiled lexicon (glosslexicon), and every equivalent of every sense is a
candidate.  The witnesses vote (WITNESSES; each only at the level that has it):

    unit        the unit's own entry: the senses of the entry the units lane matched come first
    pos         the analyzer's part of speech against the sense's
    neighbours  the sentence's words among the words the sense's human translations stood beside (a pack)
    translation the candidate in the sentence's translation (a translator, or one the caller gives)
    earlier     the same lemma chosen earlier in this run or this book
    frequency   how often the sense was met in human translations (a pack); the order of trust and agreement
    first       the dictionary's order, last

What no witness settles is the commonest or the first sense, and the evidence says `weak`.  The text is never
invented: an equivalent is a candidate's own words; `en` is composed in the chunk's order from the chosen meanings and
the endings' names, a verb or a noun put in its form by the learner's language's own dictionary (said, hands).
"""
import collections
import math
import time
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import languages                                                # noqa: E402
import glossorder                                               # noqa: E402
from glossorder import (VERB_FINAL_LEAD, BEFORE_VERB, SUBJECT_KIN, CONVERB_KEYS,  # noqa: E402,F401
                        _english_order, _hangs_on, _converb, _postpositions, _verbish, _is_subject)

# The witnesses of the chooser, by the names the record of evidence keeps (docs/glossing.md "The record").
WITNESSES = ("unit", "grammar", "pos", "government", "neighbours", "translation", "links", "nearness", "field",
             "earlier", "frequency", "first", "model", "written")
# What a choice names: a lexicon sense or unit, a grammar word, a template (an ending), the translation's word alone,
# or the first sense where nothing settled it.
CHOSE = ("sense", "unit", "grammar", "template", "translation", "first")
# Where a chunk's `en` came from: the chunk translated alone, the part of the sentence's translation answering it,
# a phrase composed in order from the chosen meanings.
EN_FROM = ("alone", "span", "composed")
EVIDENCE_V = 1
# RAISE IT when the choosing changes: the record says which rules wrote a gloss.
RULES = 1

# The analyzer's part of speech -> the dictionaries' words for it.
UPOS = {"NOUN": ("noun",), "PROPN": ("name", "propn", "noun"), "VERB": ("verb",), "AUX": ("verb", "aux"),
        "ADJ": ("adj", "adjective"), "ADV": ("adv", "adverb"), "PRON": ("pron", "pronoun"), "ADP": ("prep", "postp",
        "adp", "preposition", "postposition"), "NUM": ("num", "numeral"), "DET": ("det", "determiner"),
        "CCONJ": ("conj", "cconj"), "SCONJ": ("conj", "sconj"), "INTJ": ("intj", "interjection"),
        "PART": ("particle", "part")}
# A grammar word whose work no equivalent says, as an LLM's `en` writes it (docs/lang/<code>.md): a setting per language.
MARKERS = {"fa": {"را": "(obj.)", "رو": "(obj.)", "ای": "", "ی": ""}, "tr": {}, "it": {}}
STALE = ("obsolete", "archaic", "dated", "historical", "rare", "قدیم")
WEIGHTS = {"unit": 1.5, "pos": 1.0, "neighbours": 1.2, "translation": 2.5, "links": 2.0, "earlier": 0.8, "frequency": 1.5,
           "first": 0.3, "written": 1.6}


# --------------------------------------------------------------------- the levels used
def _levels(code, gloss, variety, levels):
    import glosslevels
    got = glosslevels.installed(code, gloss, variety)
    have = set(got.names())
    use = have if levels is None else have & set(levels)
    return got, use


def _analysis(code, sentence, use):
    if "analyzer" not in use:
        return None
    import analyzer
    try:
        r = analyzer.analyze(code, sentence, syntax=True)
        return r if r.ok else None
    except Exception:                   # noqa: BLE001  an analyzer that breaks is not there
        return None


def _upos_at(analysis, span):
    if analysis is None:
        return ""
    for t in analysis.tokens:
        if t.start < span[1] and t.end > span[0]:
            for w in t.parsed():
                if w.upos:
                    return w.upos
    return ""


def _feats_at(analysis, span):
    """The parse's features of the first word over span -> {feature: value} ({} without a parse)."""
    if analysis is None:
        return {}
    for t in analysis.tokens:
        if t.start < span[1] and t.end > span[0]:
            for w in t.parsed():
                if w.upos:
                    return dict(w.feats or {})
    return {}


_PRS = {("1", "Sing"): ("I", "me"), ("1", "Plur"): ("we", "us"), ("2", "Sing"): ("you", "you"),
        ("2", "Plur"): ("you", "you"), ("3", "Plur"): ("they", "them")}
_PRS3 = {"Masc": ("he", "him"), "Fem": ("she", "her"), "Neut": ("it", "it")}
_REFL = {"myself", "yourself", "himself", "herself", "itself", "ourselves", "yourselves", "themselves", "oneself"}


def _parse_wants(upos, feats):
    """(2, de-en 3.3 «fragte er ihn»): the English a pronoun or an article must be, by the parse's features ->
    {word} or None where the features say nothing (er Gender=Masc: he, ihn Case=Acc: him; der PronType=Art: the;
    sich Reflex=Yes: himself; welche PronType=Int: which)."""
    if upos not in ("PRON", "DET") or not feats:
        return None
    if feats.get("Reflex") == "Yes":
        third = {"himself", "herself", "itself", "themselves", "oneself"}
        return third if feats.get("Person", "3") == "3" else set(_REFL) - third
    pt = feats.get("PronType")
    if pt == "Art":
        return {"the"} if feats.get("Definite") == "Def" else {"a", "an"} if feats.get("Definite") == "Ind" else None
    if "Int" in (pt or "").split(","):       # welche PronType=Int,Rel
        return {"which", "what", "who", "whom"}
    if pt == "Prs" and feats.get("Person"):
        obj = feats.get("Case") in ("Acc", "Dat")
        p, n = feats["Person"], feats.get("Number", "Sing")
        pair = _PRS3.get(feats.get("Gender")) if (p, n) == ("3", "Sing") else _PRS.get((p, n))
        return {pair[1 if obj else 0]} if pair else None
    return None


def _content_folds(code, sentence):
    """The sentence's words a neighbour may be: not a grammar word, not one letter."""
    import glossunits
    gram = glossunits.grammar_words(code)
    out = []
    for t in re.findall(r"\w+", sentence):
        f = _fold(code, t)
        if len(f) > 2 and f not in gram and f not in out:
            out.append(f)
    return out


def _deprel_at(analysis, span):
    if analysis is None:
        return ""
    for t in analysis.tokens:
        if t.start < span[1] and t.end > span[0]:
            for w in t.parsed():
                if w.relation:
                    return w.relation
    return ""


def _ud_at(analysis, span):
    """(the parse's ids of the words at `span`, the ids they hang on outside it)."""
    ids, heads = set(), set()
    if analysis is None:
        return ids, heads
    for t in analysis.tokens:
        if t.start < span[1] and t.end > span[0]:
            for w in t.parsed():
                ids.add(w.id)
                heads.add(w.head)
    return ids, heads - ids


def _has_subject(analysis, span):
    """Does the parse give the verb at `span` a subject of its own (then its person is not said again)?"""
    if analysis is None:
        return False
    ids = set()
    for t in analysis.tokens:
        if t.start < span[1] and t.end > span[0]:
            ids |= {w.id for w in t.parsed()}
    for t in analysis.tokens:
        for w in t.parsed():
            if w.head in ids and (w.relation or "").startswith(("nsubj", "csubj")):
                return True
    return False


def _fold(code, s):
    import lookup
    return lookup._fold(s, languages.get_or_default(code))


# --------------------------------------------------------------------- the learner's language's forms
_FORMS = {}


def _form(gloss, lemma, pos, want, default="", avoid=()):
    """`lemma` in the form `want` (a set of the dictionary's form tags: {"past"}, {"plural"}, {"present", "third-person",
    "singular"}) by the learner's language's own dictionary, or the lemma where it lists none."""
    key = (gloss, lemma, pos, frozenset(want), frozenset(avoid))
    if key in _FORMS:
        got = _FORMS[key]
        return got if got is not None else (lemma if default == "" else default)
    import lookup
    out = None
    c = lookup._conn(gloss)
    if c is not None and want:
        rows = c.execute("SELECT f.form, f.note FROM form f JOIN entry e ON e.id = f.entry_id WHERE e.headword = ?"
                         " AND (? = '' OR e.pos = ?) ORDER BY f.rowid", (lemma, pos, pos)).fetchall()
        for form, note in rows:
            tags = set(re.split(r"[\s,]+", note or ""))
            if want <= tags and not tags & ({"archaic", "obsolete", "participle", "dialectal", "nonstandard",
                                             "rare", "colloquial", "common", "formal"} | set(avoid)) - want:
                out = form
                break
    if len(_FORMS) > 20000:
        _FORMS.clear()
    _FORMS[key] = out
    return out if out is not None else (lemma if default == "" else default)


# --------------------------------------------------------------------- the translation's words
# The learner's language's words that carry no meaning of their own: not counted when a span of the translation is
# checked against the lexicon, and never taken as a link.
STOP = {"en": set("""a an the of to in on at by for from with without into onto as and or but nor so if than that
    this these those there here it its it's i me my mine you your yours he him his she her hers we us our they them
    their what which who whom whose when where why how not no do does did done be is am are was were been being have
    has had having will would shall should can could may might must 's just very too also all some any""".split()),
        "it": set("""il lo la i gli le un uno una di a da in con su per tra fra e o ma se che non è sono era erano
    del dello della dei degli delle al allo alla ai agli alle dal dalla dai nel nella nei nelle sul sulla mi ti si ci
    vi ne lui lei io tu noi voi loro mio mia suo sua""".split())}


# The words that lead a verb: taken into the span of a chunk with a verb, from just before it.
VERB_LEADS = {"en": set("""i you he she it we they was were is am are had has have will would could can did do does
    not to been being don't doesn't didn't can't cannot won't isn't wasn't aren't weren't couldn't wouldn't hasn't
    haven't hadn't never""".split()), "it": set("io tu lui lei noi voi loro non ha ho hanno è sono era".split())}
# The words that lead a noun phrase: taken into a chunk's span from just before it.
LEADS = {"en": set("a an the my your his her its our their this that these those some".split()),
         "it": set("il lo la i gli le un uno una mio mia suo sua questo questa quel quella".split())}


def _stop(gloss):
    return STOP.get(gloss, STOP["en"])


_VARS = {}


def _variants(gloss, word):
    """The forms a content word of the learner's language may take in a translation: its listed forms and the
    regular endings."""
    word = word.casefold()
    key = (gloss, word)
    if key in _VARS:
        return _VARS[key]
    out = {word}
    if gloss == "en":
        for want in ({"past"}, {"plural"}, {"present", "third-person", "singular"}, {"present", "participle"},
                     {"past", "participle"}):
            for pos in ("verb", "noun"):
                f = _form(gloss, word, pos, want)
                if f:
                    out.add(f.casefold())
        base = word[:-1] if word.endswith("e") else word
        out |= {word + "s", word + "es", word + "ed", word + "d", base + "ing", word + "ing"}
        if word.endswith("y"):
            out |= {word[:-1] + "ies", word[:-1] + "ied"}
    else:                           # another learner's language: every form its own dictionary lists (dìssi, détto)
        import lookup
        c = lookup._conn(gloss)
        if c is not None:
            for (form,) in c.execute("SELECT f.form FROM form f JOIN entry e ON e.id = f.entry_id WHERE "
                                     "e.headword = ? AND f.note NOT LIKE '%auxiliary%' LIMIT 400", (word,)):
                if form and " " not in form:
                    out.add(_unaccent(form.casefold()))
    out = {_unaccent(x) for x in out} if gloss != "en" else out
    if len(_VARS) > 50000:
        _VARS.clear()
    _VARS[key] = out
    return out


def _unaccent(word):
    """A word with its stress marks off, a last accented vowel kept (dìssi: dissi; andò stays andò)."""
    import unicodedata
    if not word:
        return word
    body = "".join(ch for ch in unicodedata.normalize("NFD", word[:-1]) if not unicodedata.combining(ch))
    return unicodedata.normalize("NFC", body + word[-1])


def _same(gloss, a, b):
    """Is the translation's word `b` a form of the candidate's content word `a`?"""
    a, b = a.casefold(), b.casefold()
    if gloss != "en":
        a, b = _unaccent(a), _unaccent(b)
    if a == b or b in _variants(gloss, a):
        return True
    n = min(len(a), len(b))       # a form the lists lack: one letter of the shorter changed, three at most added
    return n >= 5 and a[:n - 1] == b[:n - 1] and abs(len(a) - len(b)) <= 3


def _content(gloss, text):
    """A candidate's content words, folded: 'to take (something) away' -> ['take', 'away']."""
    t = re.sub(r"^to ", "", clean(text).casefold()) if gloss == "en" else clean(text).casefold()
    return [x for x in re.findall(r"[^\W_]+(?:['’][^\W_]+)?", t) if x not in _stop(gloss)]


def _found(gloss, text, tw, among=None):
    """The indexes of the translation's words (tw: folded words) that the candidate `text` names, all its content
    words being there, or [] -- `among` limits the search to some words (a unit's links)."""
    want = _content(gloss, text)
    if not want:
        return []
    got = []
    for a in want:
        hit = [k for k, b in enumerate(tw) if (among is None or k in among) and _same(gloss, a, b)]
        if not hit:
            return []
        got.append(hit[0])
    return got


ADJACENT_VOTE = True    # a candidate of several words is the translation's only where its words stand together


def _together(hit, tw=None, gloss="en"):
    """Do the translation's word indexes `hit` stand together, in order: next to each other, or with one of the
    gloss language's small words between (ice cream; kick the bucket)?"""
    stop = _stop(gloss)
    return all(b == a + 1 or (b == a + 2 and tw is not None and tw[a + 1] in stop) for a, b in zip(hit, hit[1:]))


def _found_together(gloss, text, tw):
    """As _found, the candidate's content words standing together in the translation, in order -> indexes or []."""
    want = _content(gloss, text)
    stop = _stop(gloss)
    for k in range(len(tw)):
        if not _same(gloss, want[0], tw[k]):
            continue
        got, at = [k], k
        for a in want[1:]:
            nxt = next((m for m in (at + 1, at + 2) if m < len(tw) and _same(gloss, a, tw[m]) and
                        (m == at + 1 or tw[at + 1] in stop)), None)
            if nxt is None:
                break
            got.append(nxt)
            at = nxt
        if len(got) == len(want):
            return got
    return []


# --------------------------------------------------------------------- choosing one unit
NOTE_NOT_MEANING = re.compile(r"\b(form|spelling|variant|misspelling|abbreviation|contraction|romanization|"
                              r"transliteration) of\b|\b(forma|grafia|variante) di\b", re.I)


def _candidates(code, gloss, variety, u):
    import glosslexicon
    kind = u["kind"] if u["kind"] in glosslexicon.KINDS else None
    ss = glosslexicon.senses(code, gloss, u["lemma"], variety=variety, kind=kind)
    if not ss and u.get("words") and len(u["words"]) == 1 and u["words"][0] != u["lemma"]:
        ss = glosslexicon.senses(code, gloss, u["words"][0], variety=variety)
    if PASSIVE_OF and gloss == "en" and isinstance(u.get("passive_of"), dict) and u.get("entry") is None:
        ss = _passive_senses(code, gloss, variety, u["passive_of"].get("headword") or "") or ss
    pos = {(s.get("pos") or "") for s in ss}
    if pos - {"character"}:             # a character's row describes the character, never the word (君: king)
        ss = [s for s in ss if s.get("pos") != "character"]
    if pos - set(AFFIX_POS):            # a counter's or an affix's sense where the lemma is a word (本: falcons)
        ss = [s for s in ss if (s.get("pos") or "") not in AFFIX_POS or s.get("pos") == "name"]
    out = []
    for s in ss:
        for e in s["equivalents"][:3]:
            if NOTE_NOT_MEANING.search(e.get("text") or ""):
                continue                # "unhamzated form of الآن": a source's note, never a meaning
            out.append({"sense": s, "eq": e})
    for c in _written_candidates(code, gloss, variety, u, out):
        out.append(c)
    return out


PASSIVE_OF = True   # units' X شدن with no entry of its own, beside X کردن (passive_of): that entry's senses, passive


def _passive(text):
    """'to turn off' -> 'to be turned off'; 'to extinguish (a fire)' -> 'to be extinguished (a fire)'; a meaning
    that is no verb (no "to") -> None."""
    t = clean(text)
    m = re.match(r"^to ([^\W\d_]+)(.*)$", t)
    if not m:
        return None
    verb, rest = m.group(1), m.group(2)
    if verb in ("be", "become", "get"):
        return None
    pp = _form("en", verb, "verb", {"past", "participle"}) or _form("en", verb, "verb", {"past"})
    if not pp:
        pp = verb + "d" if verb.endswith("e") else verb + "ed"
    return "to be " + pp + rest


def _passive_senses(code, gloss, variety, headword):
    """The senses of the X کردن entry `headword`, each equivalent made passive (خاموش شد: was turned off), or []."""
    import glosslexicon
    out = []
    for s in glosslexicon.senses(code, gloss, headword, variety=variety) if headword else ():
        eqs = [dict(e, text=_passive(e.get("text") or "")) for e in s.get("equivalents") or ()]
        eqs = [e for e in eqs if e["text"]]
        if eqs:
            out.append(dict(s, equivalents=eqs, passive_of=headword))
    return out


_FREQ = {}


def _rank(code, word):
    """The word's place in the language's installed frequency list (1 the commonest), or None."""
    if code not in _FREQ:
        _FREQ[code] = {}
        try:
            import getfreq
            with open(getfreq.path_for(code), encoding="utf-8") as f:
                for n, line in enumerate(f, 1):
                    _FREQ[code].setdefault(line.strip().split(" ")[0], n)
        except Exception:               # noqa: BLE001  no list: no rank
            pass
    return _FREQ[code].get(word)


# A verb's forms that say it is alive: its past stem with the personal endings (Persian)
LIVING_FORMS = {"fa": ("م", "ی", "یم", "ید", "ند")}


def _living_verb(code, lemma):
    """Is the verb `lemma` said often enough that its bare form is the verb (کرد, بود), by the installed frequency
    list: two of its personal forms among the 20,000 commonest words?"""
    ends = LIVING_FORMS.get(code)
    if not ends or not lemma.endswith("ن"):
        return False
    stem = lemma[:-1]
    return sum(1 for e in ends if (_rank(code, stem + e) or 10 ** 9) <= 20000) >= 2


def _written_candidates(code, gloss, variety, u, lemma_cands):
    """The word as written, where the dictionary has it as a headword of its own that the peeled lemma's meanings are
    not (چای "tea" beside the peel چا, درود the greeting beside درودن "to reap"): its meanings join the
    candidates, marked `written`; never where the verb is a living one (کرد: did, never Kurd)."""
    import glosslexicon
    words = u.get("words") or []
    if len(words) != 1 or u["kind"] != "word" or _fold_any(words[0]) == _fold_any(u["lemma"]):
        return []
    if not _fold_any(words[0]).startswith(_fold_any(u["lemma"])[:max(1, len(_fold_any(u["lemma"])) - 1)]):
        return []                       # not a peel but a spelling units resolved (منو -> مرا): its entry stands
    base = languages.get_or_default(code).code.split(".")[0]
    if _living_verb(base, u["lemma"]):
        return []
    ss = [s for s in glosslexicon.senses(code, gloss, words[0], variety=variety) if s["origin"] in ("bilingual", "own")]
    eqs = [e for s in ss for e in s["equivalents"][:3] if e.get("text") and not NOTE_NOT_MEANING.search(e["text"])]
    if not eqs:
        return []
    mine = {clean(c["eq"]["text"]).casefold() for c in lemma_cands if c["eq"]["text"]}
    if mine & {clean(e["text"]).casefold() for e in eqs}:
        return []                       # the dictionary lists the form as the lemma's own (رفت: to go)
    usual = max(ss, key=lambda s: (s["share"], -s["n"])) if any(s["share"] for s in ss) else ss[0]
    return [{"sense": s, "eq": e, "written": words[0], "usual": s is usual and k == 0}
            for s in ss for k, e in enumerate(s["equivalents"][:3])
            if e.get("text") and not NOTE_NOT_MEANING.search(e["text"])]


def _fold_any(s):
    return (s or "").casefold().replace("\u200c", "")


def _vote(cands, u, upos, sent_folds, translation, earlier, use, use_gloss="en", text=""):
    """Each candidate's score and the witnesses that spoke for it."""
    entry = (u.get("entry") or {}).get("id")
    total = 0
    best_trust = {}                     # inside a sense its order stands over trust (çok: molto before troppo): a word
    for c in sorted(cands, key=lambda c: c["eq"].get("rank", 0)):       # counts no better trust than one before it
        k = id(c["sense"])
        best_trust[id(c["eq"])] = best_trust[k] = max(best_trust.get(k, 0), c["eq"]["trust"])
    used = set()
    if USES_VOTE and text and use_gloss != "en" and cands:
        try:
            import glossuses    # entext: which equivalents the translation uses by the gloss language's lemma; a
            got = glossuses.uses(use_gloss, [c["eq"]["text"] for c in cands], text, weak=False)
            used = {eq for eq, _ in got}        # weak (a short word's dictionary lemma: «رو» as رفتن) never
        except ImportError:
            used = set()
    for c in cands:
        s, e = c["sense"], c["eq"]
        w = []
        if entry is not None and s["origin"] in ("bilingual", "own") and str(s["entry"]).split(":")[-1] == \
                str(entry).split(":")[-1]:
            w.append(("unit", WEIGHTS["unit"], "entry %s" % entry))
        if upos and s["pos"]:
            want = UPOS.get(upos, ())
            if s["pos"].lower() in want:
                w.append(("pos", WEIGHTS["pos"], upos))
            elif want:
                w.append(("pos", -WEIGHTS["pos"], upos))
        elif POS_OVER_BARE and upos and not s["pos"] and any(
                (x["sense"]["pos"] or "").lower() in UPOS.get(upos, ()) for x in cands):
            w.append(("pos", -WEIGHTS["pos"], upos))    # (d) 95 دایم: a sense with no part of speech, where another
            #                                             has the parse's (always, constantly: ADV), is no better
        nb = s.get("neighbours") or {}
        me = {_fold_any(x) for x in (u.get("words") or [])}
        hits = [f for f in sent_folds if f in nb and f not in me]
        if hits:
            w.append(("neighbours", WEIGHTS["neighbours"] * min(1.0, math.log1p(sum(nb[f] for f in hits)) / 3),
                      " ".join(hits[:3])))
        if translation:
            # a candidate that names more of the translation's words says more of it ("ice cream" over "ice")
            hit = _found(use_gloss, e["text"], translation)
            if hit and ADJACENT_VOTE and len(hit) > 1:
                hit = _found_together(use_gloss, e["text"], translation)    # en-de 48 «aber nicht»: «Aber» and
            if hit:                                                         # «nicht» apart say no "but not"
                w.append(("translation", WEIGHTS["translation"] + 0.3 * (len(hit) - 1), e["text"]))
            elif e["text"] in used:     # USES_VOTE: the translation uses it, by lemma («طول کشيد» طول کشیدن)
                n = len([p for p in re.split(r"[\s\u200c]+", e["text"]) if p])
                w.append(("translation", WEIGHTS["translation"] + 0.3 * (n - 1), e["text"] + " (by lemma)"))
            linked = (u.get("_links") or set())
            if not (linked and set(hit) & linked):      # the links show one of its words, the rest beside it
                hit = _found(use_gloss, e["text"], translation, linked) if linked else []
            if hit and ADJACENT_VOTE and len(hit) > 1 and not _together(sorted(hit), translation, use_gloss):
                hit = []
            if hit:
                w.append(("links", WEIGHTS["links"] + 0.3 * (len(hit) - 1), e["text"]))
        if c.get("usual"):
            w.append(("written", WEIGHTS["written"], "the word as written: %s" % c["written"]))
        if c.get("written"):
            w = [x for x in w if x[0] != "unit"]
        elif any(x.get("written") for x in cands) and w and w[0][0] == "unit":
            w = w[1:]                   # the unit's entry is the peel's: no witness where the word is a headword
        if earlier.get(u["lemma"]) == e["text"]:
            w.append(("earlier", WEIGHTS["earlier"], e["text"]))
        human = sum(p["count"] for p in e["proof"] if p["kind"] in ("human", "corpus"))
        if human or s["share"]:
            w.append(("frequency", WEIGHTS["frequency"] * (0.5 * s["share"] + 0.5 * min(1.0, math.log1p(human) / 4)),
                      "%d sentences" % human))
        score = sum(x[1] for x in w)
        score += 0.25 * (8 - best_trust.get(id(e), e["trust"])) / 7 + 0.1 * (e["agree"] - 1)
        score -= 0.05 * s["n"] + 0.02 * e["rank"]
        if any(t in (s["labels"] or "") for t in STALE):
            score -= 1.0
        c["score"], c["witnesses"] = score, w
        total += 1
    return cands


ALTS_MAX = 4        # the other meanings a word keeps beside its chosen one (the writing model is shown at most four)


def _own_form(u, best, cands):
    """A phrase or idiom whose chosen word is, in another form, the word its own entry gives (the collections'
    "waited", the entry's "waiting"): the entry's form, as the collections count words as they stood elsewhere."""
    if u.get("kind") in ("word", "grammar", "name") or not best or any(x[0] == "unit" for x in best["witnesses"]):
        return best
    import glossagree
    t = (best.get("eq") or {}).get("text") or ""
    if not t or " " in t.strip():
        return best
    mine = set(glossagree._en_lemmas(t))
    for c in cands:
        o = (c.get("eq") or {}).get("text") or ""
        if c is not best and o and o != t and " " not in o.strip() and any(x[0] == "unit" and x[1] > 0
                                                                           for x in c["witnesses"]) \
                and mine & set(glossagree._en_lemmas(o)):
            return dict(best, eq=dict(best["eq"], text=o))
    return best


def _choose(code, gloss, variety, u, ctx):
    """One unit chosen -> (WordChoice, its endings)."""
    import glossendings
    sentence, analysis, use = ctx["sentence"], ctx["analysis"], ctx["use"]
    endings = []
    try:
        endings = glossendings.endings(code, gloss, u, analysis=analysis, sentence=sentence, variety=variety) or []
    except Exception:                   # noqa: BLE001  an ending not named is no fault
        endings = []
    upos = _upos_at(analysis, u["span"])
    import glossphrase
    base_code = languages.get_or_default(code).code.split(".")[0]
    surface = " ".join(u.get("words") or ()) or sentence[u["span"][0]:u["span"][1]]
    form_aux = glossphrase.AUX_FORMS.get(base_code, {}).get(surface.casefold())
    if form_aux and u["kind"] in ("grammar", "word") and len(u.get("words") or [surface]) == 1:
        u = dict(u, lemma=form_aux[0])
        if not any(e.get("key") == "form" for e in endings):
            endings = list(endings) + [{"span": list(u["span"]), "piece": "", "name": form_aux[1], "feature": "",
                                        "key": "form"}]
    if (u["lemma"] in glossphrase.AUX.get(base_code, ()) or u["lemma"] in glossphrase.MODALS.get(base_code, {})) and \
            glossphrase.aux_equivalent(base_code, gloss, u["lemma"]):
        if u["kind"] in ("grammar", "word"):        # a verb of its own: said by its endings, or taken into its group
            w = _word(u, None, [], "grammar", endings, upos)
            w["aux"] = u["lemma"]
            w["equivalent"] = glossphrase.aux_equivalent(base_code, gloss, u["lemma"])
            w["how"] = "an auxiliary"
            w["has_subject"] = _has_subject(analysis, u["span"])
            w["parsed"] = analysis is not None
            return w, endings
    periph = PERIPHRASTIC_FINAL and base_code == "en" and hasattr(glossphrase, "periphrastic") and \
        glossphrase.periphrastic(surface, u["lemma"]) is not None    # be going to, used to: one auxiliary
    function = periph or u["kind"] == "grammar" or upos in ("ADP", "DET", "PRON", "CCONJ", "SCONJ", "PART") or (
        base_code == "tr" and u["lemma"].casefold() == "o")      # o, onu, onunla: the pronoun, parsed or not
    mark = glossphrase.grammar(base_code, gloss, surface, u["lemma"], upos=upos) if function else None
    if mark == "that" and base_code == "tr" and u["lemma"].casefold() == "o" and gloss == "en" and (
            upos == "PRON" or any(e.get("key") == "with" for e in endings or ())):   # onunla: units' pronoun + -lA
        mark = "he/she"                 # o, onu, ona: the pronoun (him/her as the object), never "that"
    table = mark                        # glossphrase's closed list: one fixed word (دیگر other, بعد after)
    if mark is None and u["kind"] == "grammar":
        mark = MARKERS.get(base_code, {}).get(u["lemma"])
    if AUX_NOTE and mark is None and u["kind"] == "grammar" and gloss == "en" and (u.get("note") or "").strip():
        note = u["note"].strip()        # units' auxiliary (hi -ने लगना "begin"): its note is its meaning, never
        w = _word(u, None, [], "grammar", endings, upos)      # the vote over its verb's senses ("to seem")
        w["aux_note"] = note
        if note.startswith("-"):
            w["marker"] = ""            # रहा "-ing": the main verb's form says it
        elif note.split()[0] in AUX_NOTE_SAID:
            w["marker"] = note          # सकना "can", चुकना "already": said as they are
        else:
            w["equivalent"] = "to " + note      # "begin", "keep on", "have to": a verb its endings conjugate
            w["how"] = "the auxiliary's note (units)"
        return w, endings
    named = _grammar_name(base_code, gloss, u, endings)
    if named:                           # units names it by what it does (的 of, 's; は (topic)): never a sense
        mark = named
    fallback = None
    if GRAMMAR_FALLBACK and table is not None and mark == table and table and not table.startswith("(") and \
            u["lemma"] not in MARKERS.get(base_code, {}) and not periph:     # 50, 102: را is a label, never a
        #                                                                  sense ("about"); an auxiliary's is final
        fallback, mark = table, None    # chosen like any word first; the list's word where nothing chooses
    if mark is not None:
        w = _word(u, None, [], "grammar", endings, upos)
        w["marker"] = mark
        if mark.startswith("(") and not named:
            w["label"] = True           # a closed list's label (را: "(obj.)"), not a name units give (は: (topic))
        return w, endings
    sign = None
    frequent = NAMES and NAME_FREQUENT and u["kind"] == "word" and ctx.get("frequent") and \
        lookup_fold(surface, languages.get_or_default(code)) in ctx["frequent"]     # part 2: Ron, not "thigh"
    if u.get("sort") == "name" or (upos == "PROPN" and u["kind"] == "word") or frequent:
        sign = _name_sign(code, gloss, u, upos, ctx, surface) if NAMES and NAME_STRICT else "units"
        if sign:
            w = _word(u, None, [], "name", endings, upos)
            w["name_sign"] = sign
            return w, endings
    cands = _candidates(code, gloss, variety, u)
    u_subj = _has_subject(analysis, u["span"])
    cands = [c for c in cands if c["eq"]["text"]]
    if u["kind"] == "grammar":
        cands = [c for c in cands if len(clean(c["eq"]["text"]).split()) <= 2 and c["eq"]["trust"] <= 4]
    if not cands and fallback is not None:
        w = _word(u, None, [], "grammar", endings, upos)
        w["marker"] = fallback
        w["label"] = fallback.startswith("(")
        return w, endings
    if not cands:
        return _word(u, None, [], "none", endings, upos), endings
    _vote(cands, u, upos, ctx["folds"], ctx.get("tw") or [], ctx["earlier"], use, gloss, ctx.get("translation") or "")
    cands.sort(key=lambda c: -c["score"])
    if PARSE_CLASS and upos in CLOSED_POS and cands and (cands[0]["sense"].get("pos") or "") == "verb":
        level = [c for c in cands if (c["sense"].get("pos") or "") in CLOSED_POS[upos] and
                 c["score"] >= cands[0]["score"] - 1e-6]
        if level:                       # de 117.1 «seiner» DET: "his" level with "to be" wins; never more than a
            cands = level[:1] + [c for c in cands if c is not level[0]]     # tie (der stays "the", not "who")
    best = cands[0]
    if _spelt_as_name(surface, u, cands, ctx.get("translation") or "", code):
        return _word(u, None, [], "name", endings, upos), endings
    strong = {x[0] for x in best["witnesses"] if x[1] > 0} - {"pos", "first"}
    if fallback is not None and (not strong & {"translation", "links"} or
                                 (not LIST_YIELDS and clean(best["eq"]["text"]).casefold() == fallback.casefold())):
        if GRAMMAR_TO_WRITER and "writing" in use and not fallback.startswith("("):
            # (129's arm) nothing confirms a sense: no word of ours is said; the writer is offered the listed senses
            w = _word(u, best, cands, "grammar", endings, upos)
            w["alts"] = [{"equivalent": best["eq"]["text"], "sense": best["sense"]["id"], "votes": 0}] + w["alts"]
            w["equivalent"], w["grammar_word"], w["offered"] = "", True, True
            return w, endings
        w = _word(u, None, [], "grammar", endings, upos)     # no meaning the translation confirms (its words or the
        w["marker"] = fallback                               # sentence model's links; the entry, the count and the
        w["label"] = fallback.startswith("(")                # words beside it chose "more" in 129): the list's word
        return w, endings
    if not strong and best["sense"]["n"] > 1:
        # the analyzer's part of speech alone does not carry a late sense over the dictionary's order (yol: path,
        # not "contiguous"): it chooses among the first two senses only
        early = [c for c in cands if c["sense"]["n"] <= 1]
        if early:
            best = early[0]
            cands = [best] + [c for c in cands if c is not best]
    if "writing" in use:
        best, cands = _ask_writing(code, gloss, sentence, u, best, cands, strong)
    if best.get("written"):
        u = dict(u, lemma=best["written"], entry=None)
    best = _own_form(u, best, cands)
    parse_object = False
    if NEG_SENSE:
        best = _negation_fits(best, cands, lambda: _negated(code, gloss, variety, ctx))
    if PARSE_DECIDES and gloss == "en":     # (2) the parse's gender, case, article decide before any count
        wants = _parse_wants(upos, _feats_at(analysis, u["span"]))
        if wants and clean(best["eq"]["text"]).casefold() not in wants:
            best = next((c for c in cands if clean(c["eq"]["text"]).casefold() in wants), best)
        parse_object = bool(wants) and len(wants) == 1 and \
            OBJECT_FORM.get(gloss, {}).get(clean(best["eq"]["text"])) in wants    # ihn: he -> him
    chose = "grammar" if u["kind"] == "grammar" else ("unit" if u["kind"] != "word" else "sense")
    if not best["witnesses"]:
        chose = "first" if chose == "sense" else chose
    ctx["earlier"][u["lemma"]] = best["eq"]["text"]
    w = _word(u, best, cands, chose, endings, upos)
    if PARSE_DECIDES and gloss == "en" and parse_object:
        w["parse_object"] = True
    w["has_subject"] = u_subj
    w["parsed"] = analysis is not None
    if fallback is not None:
        w["grammar_word"] = True        # a grammar word chosen as a word: its vocabulary line as before (none)
    return w, endings


MODEL_ASKED = collections.Counter()     # the writing model's questions and their seconds, per job (for the drives)
MODEL_SECONDS = collections.Counter()
MODEL_TIE = 0.3                         # the witnesses decide where the best meaning leads the next by this much


def _ask_writing(code, gloss, sentence, u, best, cands, strong):
    """Where nothing else decided (no witness but the part of speech and the dictionary's order, or the first two
    meanings within MODEL_TIE), the writing model orders the meanings (or picks, where only that was earned): its
    first comes first, with the witness `model`. Alone it is an order, never sure; with one other witness for the
    same meaning it is that witness agreed."""
    import time
    jobs = glosslevels_jobs(code, gloss) & {"order", "pick"}
    if not jobs:
        return best, cands
    import glossmodel
    opts, seen = [], set()
    for c in cands:
        k = clean(c["eq"]["text"]).casefold()
        if k and k not in seen:
            seen.add(k)
            opts.append(c)
        if len(opts) >= 6:
            break
    if len(opts) < 2:
        return best, cands
    if strong and best["score"] - opts[1]["score"] >= MODEL_TIE:
        return best, cands
    options = [{"equivalent": clean(c["eq"]["text"]), "definition": (c["sense"].get("definition") or "")[:200]}
               for c in opts]
    t0 = time.monotonic()
    first = None
    if "order" in jobs:
        got = glossmodel.order(code, gloss, sentence, list(u["span"]), options)
        MODEL_ASKED["order"] += 1
        first = got[0] if got else None
    elif "pick" in jobs:
        first = glossmodel.pick(code, gloss, sentence, list(u["span"]), options)
        MODEL_ASKED["pick"] += 1
    MODEL_SECONDS["order" if "order" in jobs else "pick"] += time.monotonic() - t0
    if first is None:
        return best, cands
    chosen = opts[first]
    chosen["witnesses"] = list(chosen["witnesses"]) + [("model", 0.01, "writing model's order")]
    return chosen, [chosen] + [c for c in cands if c is not chosen]


def glosslevels_jobs(code, gloss):
    """The writing model's earned jobs for this language (and smoothing for this learner's language)."""
    try:
        import glossmodel
        return set(glossmodel.earned_jobs(code, gloss))
    except Exception:                   # noqa: BLE001  no model: nothing to ask
        return set()


# Where a source's composed phrase is smoothed. "off": never; "sure": only a chunk whose every unit is sure; absent:
# wherever the job was earned. Persian is off: in the five-level review smooth made it worse at every size (it
# reorders a wrong composed phrase into another wrong one), and the gate "sure" too (on the chunks it changed fa-en
# 3 better, 8 worse; fa-it 3 better, 5 worse).
SMOOTH_BY_SOURCE = {"fa": "off"}


WRITE = True            # 6.L: a chunk still composed written by the writing model (glossmodel.compose), where it
                        # earned writing for the pair, then held to `_written_keeps`; on (accepted 2026-12-23)
WRITE_SECONDS = []      # the seconds each chunk's writing took (the drives read it)
WRITE_THROWN = []       # [(chunk, written, why)]: what the content check threw away (the drives read it)


def _written(code, gloss, sentence, chunk, translation, words, mine, composed, others=(), lead=None):
    """The writing model's gloss for a chunk still composed, or None (no model, not earned, the lane's check, the
    same words, this content check, or the guards of step 4c: `others`, the translation's words the division gives
    to other chunks)."""
    try:
        import glossmodel
        units = glossmodel.write_units(sentence, words, mine, gloss, translation=translation)
        for u in units:                 # B2: no vulgar meaning offered unless the translation says it
            u["meanings"] = _decent(gloss, u.get("meanings") or [], translation)
        if lead:
            units = _lead_units(gloss, units, lead)
        t0 = time.time()
        MODEL_ASKED["write"] += 1
        got = glossmodel.compose(code, gloss, sentence, translation, chunk, units, composed)
        WRITE_SECONDS.append(time.time() - t0)
    except Exception:                   # noqa: BLE001  a model that fails: the composed gloss stands
        return None
    if not got:
        return None
    why = _written_keeps(gloss, got, composed, units, translation)
    if why:
        WRITE_THROWN.append((chunk, got, why))
        return None
    if WRITE_GUARDS.get("names") and translation:
        got = _names_as_translation(got, translation)       # B1: Hari -> Harry, the gloss kept
    why = _written_guards(gloss, got, composed, _guard_units(words, mine), others, _guard_agree(gloss), chunk,
                          translation or "")
    if why:
        WRITE_GUARDED.append((chunk, got, why))
        if not WRITE_GUARD_RECORD:
            return None
    return " ".join(str(got).split()).rstrip(" .!?;:,")    # the chunk's own punctuation is added after


FLAGGED_WRITE = False   # 5b: a span glossscore.attribute flags (its words for the chunk are not the span's) written
                        # by the writing model from attribute's words; off until the final read reports it both ways
FLAGGED_SECONDS = []    # the seconds each flagged span's writing took (the drives read it)


def _flagged_written(code, gloss, sentence, chunk, spans, j, translation, tspans, tw, en, words, mine, memo):
    """A span attribute flags, written: None where attribute agrees with the span (or answers nothing, or the model
    writes nothing); else the gloss written from attribute's own words for the chunk (one run of the translation,
    else the whole translation), each unit's meaning that run says first.  Where the pair earned "pick", the model
    chooses among the span, attribute's run and the written gloss.  `memo` keeps attribute's answer for the sentence."""
    import glossmodel
    import glossscore
    if "got" not in memo:
        t0 = time.time()
        try:
            memo["got"] = glossscore.attribute(code, gloss, sentence, [list(x) for x in spans], translation,
                                               [list(t) for t in tspans])
        except Exception:               # noqa: BLE001  no attribute: the span stands
            memo["got"] = None
        ATTRIBUTE_SECONDS.append(time.time() - t0)
    got = memo["got"]
    if not got or len(got.get("strength") or ()) != len(tspans):
        return None
    A = [k for k, row in enumerate(got["strength"]) if j < len(row) and row[j] >= glossscore.ATTRIBUTE_STRONG
         and row[j] == max(row)]
    ew = [x.casefold() for x in re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)?", en or "")]
    S = next((list(range(st, st + len(ew))) for st in range(len(tw)) if ew and tw[st:st + len(ew)] == ew), None)
    if S is None:
        S = [k for k, w in enumerate(tw) if w in ew]
    if not A or A == S:
        return None
    run = translation[tspans[A[0]][0]:tspans[A[-1]][1]] if A == list(range(A[0], A[-1] + 1)) else None
    said = set(re.findall(r"\w+", (run or "").casefold()))
    units = glossmodel.write_units(sentence, words, mine, gloss, translation=translation)
    for u in units:
        m = _decent(gloss, u.get("meanings") or [], translation)
        lead = [x for x in m if set(re.findall(r"\w+", x.casefold())) & said][:1]
        u["meanings"] = lead + [x for x in m if x not in lead]
    t0 = time.time()
    MODEL_ASKED["write flagged"] += 1
    try:
        w = glossmodel.write(code, gloss, sentence, run or translation, chunk, units)
    except Exception:                   # noqa: BLE001
        w = None
    FLAGGED_SECONDS.append(time.time() - t0)
    if not w:
        return None
    w = " ".join(str(w).split()).rstrip(" .!?;:,")
    if WRITE_GUARDS.get("names"):
        w = _names_as_translation(w, translation)
    if _written_guards(gloss, w, "", _guard_units(words, mine), set(), None, chunk, translation):
        return None                     # B1, B2 and the negation: the span stands
    if "pick" in glossmodel.earned_jobs(code, gloss):
        opts = []
        for x in (en, run, w):
            x = (x or "").rstrip(" .!?;:,")
            if x and x.casefold() not in [o.casefold() for o in opts]:
                opts.append(x)
        try:
            k = glossmodel.pick(code, gloss, sentence, list(spans[j]), [{"equivalent": o} for o in opts])
        except Exception:               # noqa: BLE001
            k = None
        if isinstance(k, int) and 0 <= k < len(opts):
            return opts[k]
    return w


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
    return " ".join(out)


LEAD_BY_ATTRIBUTE = False   # B3: the meaning attribute's words for the chunk say leads each unit given to the model


def _lead_units(gloss, units, said):
    """B3: `units` (write_units' shape) with, in each, the meaning whose content words `said` (attribute's folded
    words for the chunk) has, or a form of one, put first; the others in their order."""
    out = []
    for u in units:
        m = list(u.get("meanings") or [])
        lead = [x for x in m if any(w in said or any(_same(gloss, w, y) for y in said)
                                    for w in (_content(gloss, x) or re.findall(r"\w+", x.casefold())))][:1]
        out.append(dict(u, meanings=lead + [x for x in m if x not in lead]))
    return out


def _attribute_words(code, gloss, sentence, spans, j, translation, tspans, tw, memo):
    """attribute's folded words for chunk j (asked once a sentence, kept in `memo`), or an empty set."""
    import glossscore
    if "got" not in memo:
        t0 = time.time()
        try:
            memo["got"] = glossscore.attribute(code, gloss, sentence, [list(x) for x in spans], translation,
                                               [list(t) for t in tspans])
        except Exception:               # noqa: BLE001
            memo["got"] = None
        ATTRIBUTE_SECONDS.append(time.time() - t0)
    got = memo["got"]
    if not got or len(got.get("strength") or ()) != len(tspans):
        return set()
    return {tw[k] for k, row in enumerate(got["strength"]) if j < len(row) and row[j] >= glossscore.ATTRIBUTE_STRONG
            and row[j] == max(row)}


FLAGGED_SECOND = False  # (iv): a flagged span takes the second translation's span its own attribute confirms


def _fold_words(text):
    return {re.sub(r"['’]s$", "", x.casefold()) for x in re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)?", text or "")}


def _second_confirms(code, gloss, sentence, spans, j, translation, tspans, tw, en, two, got2, memo, memo2):
    """(iv): attribute flags the span `en` of the first translation (its words for chunk j are other words), and run
    on the second translation it gives chunk j exactly the second's span `got2`."""
    a1 = _attribute_words(code, gloss, sentence, spans, j, translation, tspans, tw, memo)
    if not a1 or a1 == _fold_words(en):
        return False
    a2 = _attribute_words(code, gloss, sentence, spans, j, two["t"], two["spans"], two["tw"], memo2)
    return bool(a2) and a2 == _fold_words(got2)


def _written_keeps(gloss, written, composed, units, translation):
    """None where every word of meaning the written gloss says is one the composed gloss, a unit's meanings or the
    sentence's translation says too (no meaning added); else why not."""
    stop = _stop(gloss)
    said = []
    for t in [composed, translation or ""] + [m for u in units or () for m in u.get("meanings") or ()]:
        said += [x.casefold() for x in re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)?", str(t))]
    for x in re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)?", str(written)):
        f = x.casefold()
        if f in stop or any(_same(gloss, f, y) or _same(gloss, y, f) for y in said):
            continue
        return "a word of meaning no source says: %s" % x
    return None


WRITE_GUARDS = {"negation": True, "other": True, "units": False, "shorter": False, "names": True, "vulgar": True}
# step 4c, measured on step 4's readers (the written glosses each would refuse): the negation 3 wrong of 3, another
# chunk's word 1.5 wrong of 2; a unit not said refused 26 right and 25 usable against 29 wrong, much shorter 3 good of
# 3: those two are off
EXPLETIVE_NEG = re.compile(r"(?i)\b(?:finch[éè]|prima che|a meno che) non\b|\bnon vedo l['’]ora\b")
# a negation the source writes that negates nothing (finché non sono andato "until I went"): no negation to keep
WRITE_GUARD_RECORD = False  # measuring only: what the guards would refuse is recorded (WRITE_GUARDED), never refused
WRITE_GUARDED = []          # [(chunk, written, why)]: read by the drives


REFUSE_FLAGGED = None   # 1(d): a span attribute flags refused: None (kept), "composed", "shorter" (the words both the
#                         span and attribute give, one run) or "words" (the units' first meanings side by side)
#                         measured on fa-en's 150, each against keeping the span: composed lost 16.5 to 4.5 (25
#                         changed), shorter 11.5 to 3.5 (18), words 28 to 2 (32): kept off


def _refuse_flagged(mode, translation, tspans, A, S, words, mine, composed):
    """(en, from) for a flagged span refused by `mode`, or None where it is kept."""
    if not mode:
        return None
    if mode == "shorter":
        both = sorted(set(A) & set(S))
        if both and both == list(range(both[0], both[-1] + 1)):
            return translation[tspans[both[0]][0]:tspans[both[-1]][1]], "span"
        return composed, "composed"
    if mode == "words":
        said = [words[i].get("equivalent") or "" for i in mine if words[i]["unit"].get("kind") != "grammar"]
        said = [x for x in said if x]
        return (" · ".join(said), "words") if said else (composed, "composed")
    return composed, "composed"


FLAG_REFUSED = []       # [(chunk, span, refused to, how)]: read by the drives
WRITE_OTHERS_BY_ATTRIBUTE = True   # 1(c): the translation words attribute gives another chunk strongly are "another
#                                   chunk's words" for a written gloss's guard (128); on: 1 better, 1 same of 2


def _attributed_elsewhere(got, tw, j):
    """The translation's (folded) words attribute gives strongly to a chunk other than `j` and not to `j`."""
    import glossscore
    out = set()
    for k, row in enumerate((got or {}).get("strength") or ()):
        if k < len(tw) and row and max(row) >= glossscore.ATTRIBUTE_STRONG and row.index(max(row)) != j and \
                not (j < len(row) and row[j] >= glossscore.ATTRIBUTE_STRONG):
            out.add(tw[k])
    return out


def _guard_units(words, mine):
    """The chunk's units as the guards read them: grammar (and a word absorbed or a marker) apart, the meanings the
    chooser holds (the chosen first)."""
    out = []
    for i in mine:
        w = words[i]
        ms = []
        for eq in [w.get("equivalent") or ""] + [x.get("equivalent") or "" for x in w.get("alts") or ()]:
            t = re.sub(r"\s*[\(\[][^()\[\]]*[\)\]]", "", eq).strip(" ?!.;:,")
            if t and t not in ms:
                ms.append(t)
        grammar = w["unit"]["kind"] == "grammar" or w.get("absorbed") is not None or w.get("marker") is not None
        out.append({"kind": "grammar" if grammar else w["unit"]["kind"], "meanings": ms,
                    "pos": w["unit"].get("pos") or ""})
    return out


def _guard_agree(gloss):
    """agree(unit, word) -> glossagree's kinds by which word agrees with one of the unit's meanings, or None."""
    try:
        import glossagree
    except Exception:                   # noqa: BLE001
        return None

    def f(u, x):
        try:
            return {k if isinstance(k, str) else k.get("kind") for k in
                    glossagree.agree(gloss, x, list(u.get("meanings") or ())[:4], u.get("pos") or "") or ()}
        except Exception:               # noqa: BLE001
            return set()
    return f


_VULGAR = {}


def _vulgar(gloss, word):
    """The learner's dictionary labels `word` vulgar or offensive in every sense it has (fuck, shit; not bloody)."""
    k = (gloss, word.casefold())
    if k not in _VULGAR:
        tags = []
        try:
            import lookup
            c = lookup._conn(gloss)
            if c is not None:
                tags = [r[0] or "" for r in c.execute("SELECT sense_tags FROM entry WHERE headword = ?", (k[1],))]
        except Exception:               # noqa: BLE001
            tags = []
        senses = [t for x in tags for t in x.split("\n")]
        _VULGAR[k] = bool(senses) and all("vulgar" in t or "offensive" in t for t in senses)
    return _VULGAR[k]


def _decent(gloss, meanings, translation=""):
    """B2: a unit's meanings as the writing model is offered them: none the dictionary labels vulgar in every sense,
    unless the translation says that word."""
    said = {x.casefold() for x in re.findall(r"[^\W\d_]+", translation or "")}
    return [m for m in meanings if not any(_vulgar(gloss, x) and x.casefold() not in said
                                           for x in re.findall(r"[^\W\d_]+", m))]


def _unmeant_vulgar(gloss, text, units):
    """B2: a word of `text` labelled vulgar in every sense that no unit's meanings say, or None."""
    meant = {x.casefold() for u in units or () for t in u.get("meanings") or () for x in re.findall(r"[^\W\d_]+", t)}
    return next((x for x in re.findall(r"[^\W\d_]+", str(text)) if x.casefold() not in meant and _vulgar(gloss, x)),
                None)


def _misspelt_name(text, translation, composed="", gloss="en"):
    """B1: a name `text` writes that the translation and the composed gloss do not (every Granjer, Haggard, Hari),
    or None: a capitalised word neither writes, that resembles a name of the translation, or that is no word of the
    learner's dictionary in small letters and does not open the gloss (Now, There: a capital that is no name)."""
    import difflib
    have = {x.casefold() for x in re.findall(r"[^\W\d_]+", (translation or "") + " " + (composed or ""))}
    names = [x for x in re.findall(r"[^\W\d_]+", translation or "") if x[:1].isupper()]
    toks = re.findall(r"[^\W\d_]+", str(text))
    for k, x in enumerate(toks):
        if not x[:1].isupper() or x == "I" or x.casefold() in have:
            continue
        if any(difflib.SequenceMatcher(None, x.casefold(), n.casefold()).ratio() >= 0.6 for n in names):
            return x
        if k > 0 and not _common_word(x.casefold()) and x.casefold() not in _stop(gloss):
            return x
        if k == 0 and not _common_word(x.casefold()) and x.casefold() not in _stop(gloss) and not _known(gloss, x):
            return x
    return None


def _names_as_translation(text, translation):
    """B1: each capitalised word of `text` that the translation does not write but resembles one of its names
    closely (Hari: Harry, Granjer: Granger) put as the translation writes it."""
    import difflib
    names = [x for x in re.findall(r"[^\W\d_]+", translation or "") if x[:1].isupper()]
    have = {x.casefold() for x in re.findall(r"[^\W\d_]+", translation or "")}

    def fix(m):
        x = m.group(0)
        if not x[:1].isupper() or x.casefold() in have:
            return x
        best = max(names, key=lambda n: difflib.SequenceMatcher(None, x.casefold(), n.casefold()).ratio(), default=None)
        if best and difflib.SequenceMatcher(None, x.casefold(), best.casefold()).ratio() >= 0.6:
            return best
        return x
    return re.sub(r"[^\W\d_]+", fix, str(text))


def _known(gloss, word):
    """The learner's dictionary has `word` in small letters, of any part of speech."""
    try:
        import lookup
        c = lookup._conn(gloss)
        return c is not None and c.execute("SELECT 1 FROM entry WHERE headword = ? LIMIT 1",
                                           (word.casefold(),)).fetchone() is not None
    except Exception:                   # noqa: BLE001
        return False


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


def _smooth_allowed(code, words, mine):
    rule = SMOOTH_BY_SOURCE.get(languages.get_or_default(code).code.split(".")[0])
    if rule == "off":
        return False
    if rule == "sure":
        return all(not words[i]["evidence"]["weak"] for i in mine if words[i]["unit"]["kind"] != "grammar"
                   and words[i].get("marker") is None and words[i].get("absorbed") is None)
    return True


def _smooth(code, gloss, en):
    """A composed or part chunk's phrase made natural by the writing model: only an order or the small words may
    change (`glossmodel.same_meaning`), else the phrase stands."""
    import time
    import glossmodel
    m = re.match(r"^(.*?)([.!?:;,”\"…]*)$", en.strip(), re.S)
    body, tail = m.group(1), m.group(2)
    if len(body.split()) < 2 or "smooth" not in glosslevels_jobs(code, gloss):
        return None
    t0 = time.monotonic()
    got = glossmodel.smooth(code, gloss, body)
    MODEL_ASKED["smooth"] += 1
    MODEL_SECONDS["smooth"] += time.monotonic() - t0
    if not got or not glossmodel.same_meaning(body, got, gloss):
        return None
    return got + tail


def _split(code, gloss, variety, u, ctx, always=False):
    """A unit of several words that no source explains (it.wiktionary's «un giorno» with no short meaning) is read in
    its words, each as the units lane reads a word alone -> [WordChoice], or [] where that explains nothing either."""
    import glossunits
    pieces = u.get("pieces") or ()
    if len(pieces) < 2 or u["kind"] == "name" or u.get("sort") == "name":
        return []                       # a name is said as written (هرمیون گرنجر), never in words (هر "every")
    sentence, out, listed = ctx["sentence"], [], None
    for a, b in pieces:
        try:
            got = glossunits.units(code, sentence[a:b], variety=variety) or []
        except Exception:               # noqa: BLE001
            got = []
        for v in got:
            v = dict(v, span=[v["span"][0] + a, v["span"][1] + a],
                     pieces=[[x + a, y + a] for x, y in (v.get("pieces") or [v["span"]])], _links=u.get("_links"))
            w, _end = _choose(code, gloss, variety, v, ctx)
            w["evidence"]["split"] = u["lemma"]
            if JOINED_TOLD and listed is None:
                listed = _ordinary_meanings(code, gloss, u["lemma"])
            if JOINED_TOLD and not listed:  # (6) 119 دست کردن: units' join no dictionary lists -- the writer is told
                w["joined"] = u["lemma"]    # its pieces are one unit with no listed meaning
            out.append(w)
    return out if always or any(w["equivalent"] or w.get("marker") is not None for w in out) else []


def _pieces_elsewhere(code, gloss, variety, words, spans, ctx):
    """A unit whose pieces lie in two chunks (گردن … زد over a cut): its meaning stays on the chunk of its first piece,
    and each piece in another chunk is read there as its own word in its own form ("struck"), as an LLM writes it, so
    no chunk of the sentence is left with no en -> the piece words, each marked `piece_of` the unit's lemma."""
    import glossunits
    sentence = ctx["sentence"]

    def chunk_of(x):
        return next((j for j, (s, e) in enumerate(spans) if s <= x < e), None)
    out = []
    for w in words:
        own = chunk_of(w["span"][0])
        for a, b in w["unit"].get("pieces") or ():
            if chunk_of(a) in (None, own):
                continue
            try:
                got = glossunits.units(code, sentence[a:b], variety=variety) or []
            except Exception:           # noqa: BLE001
                got = []
            for v in got:
                v = dict(v, span=[v["span"][0] + a, v["span"][1] + a],
                         pieces=[[x + a, y + a] for x, y in (v.get("pieces") or [v["span"]])])
                pw, _end = _choose(code, gloss, variety, v, ctx)
                pw["evidence"]["piece_of"] = w["lemma"]
                pw["deprel"] = w.get("deprel")
                out.append(pw)
    return out


def _word(u, best, cands, chose, endings, upos):
    sense = best["sense"] if best else None
    wit = [{"w": w, "for": 0, "weight": round(x, 3), "ref": ref} for (w, x, ref) in (best["witnesses"] if best else ())
           if x > 0]
    alts, seen = [], set()
    for c in cands[1:]:
        k = c["eq"]["text"].casefold()
        if k in seen or k == (best["eq"]["text"].casefold() if best else ""):
            continue
        seen.add(k)
        alts.append({"equivalent": c["eq"]["text"], "sense": c["sense"]["id"], "votes": round(c["score"], 3)})
        if len(alts) >= ALTS_MAX:
            break
    kinds = {w["w"] for w in wit}
    proofs = {p["kind"] for p in best["eq"]["proof"]} if best else set()
    rival = next((c for c in cands[1:] if clean(c["eq"]["text"]).casefold() != clean(best["eq"]["text"]).casefold()),
                 None) if best else None
    margin = (best["score"] - rival["score"]) if best and rival else (9.0 if best else 0.0)
    confirmed = bool(best) and bool(kinds & {"translation", "links"} or len({c["sense"]["id"] for c in cands}) == 1
                                    or u.get("kind") in ("compound-verb", "split-verb", "idiom", "phrase")
                                    and "unit" in kinds)
    return {"span": list(u["span"]), "unit": u, "lemma": u["lemma"], "upos": upos, "confirmed": confirmed,
            "sense": ({"id": sense["id"], "definition": sense["definition"], "labels": sense["labels"],
                       "source": sense["origin"]} if sense else None),
            "equivalent": best["eq"]["text"] if best else "",
            "explanation": "", "alts": alts, "endings": endings, "sound": "", "voc": "",
            "how": _how(chose, wit, best, cands),
            "evidence": {"v": EVIDENCE_V, "chose": ("sense:%s" % sense["id"]) if sense and chose in ("sense", "unit")
                         else chose, "witnesses": wit, "agree": len(kinds - {"first"}) + (len(proofs) > 1),
                         "weak": (not (kinds - {"first", "unit", "model"})) or (margin < 0.3 and "model" not in kinds),
                         "margin": round(margin, 3), "trust": best["eq"]["trust"] if best else None,
                         "proofs": sorted(proofs)}}


def _how(chose, wit, best, cands=()):
    """Why the word reads as it does, in a reader's words; never against the choice."""
    if chose == "name":
        return "a name"
    if chose == "grammar" and not best:
        return "a grammar word"
    if chose == "none" or not best:
        return "nothing in the dictionaries"
    said = {"unit": "the unit's own entry", "pos": "its part of speech", "neighbours": "the words beside it",
            "translation": "the translation uses it", "links": "the sentence model links it to the translation",
            "earlier": "chosen earlier in this text",
            "frequency": "the commonest in human translations", "written": "the dictionary's usual meaning",
            "model": "the writing model's order"}
    parts = [said[w["w"]] for w in sorted(wit, key=lambda w: -w["weight"]) if w["w"] in said]
    if parts:
        return "; ".join(dict.fromkeys(parts))
    only = {clean(c["eq"]["text"]).casefold() for c in cands if c["eq"]["text"]}
    return "its only meaning" if len(only) <= 1 else "the dictionary's usual meaning"


# --------------------------------------------------------------------- composing a chunk
PREFIX_KEYS = ("my", "your", "his", "our", "your-pl", "their", "to", "in", "from", "of", "with", "without", "like",
               "by", "when", "while", "if", "full of", "little", "same")
PERSON_KEYS = ("I", "you", "he", "we", "you-pl", "they")
SUBJECTS = {"I", "you", "he, she", "we", "you (pl.)", "they", "io", "tu", "lui, lei", "noi", "voi", "loro"}


def clean(eq):
    """An equivalent as a gloss writes it: the parentheses and the dictionary's stops off ("with (someone)" -> "with",
    "what?" -> "what")."""
    t = re.sub(r"\s*[\(\[][^()\[\]]*[\)\]]", "", eq or "").strip()
    return t.strip(" ?!.;:,") or (eq or "").strip()


def _phrase(gloss, w):
    """One unit's part of `en`: its equivalent, put in the form its endings name (glossphrase's templates), the endings
    that a learner's language writes before a word (my, to, in) before it."""
    import glossphrase
    if w.get("absorbed") is not None:
        return ""                       # an auxiliary said inside its verb
    if w.get("marker") is not None:
        if COMPOSED_CLEAN and w.get("label"):
            return ""                   # (8) 45, 74: a label of ours ("(obj.)") is no English of the meaning line
        return w["marker"]
    eq = clean(w["equivalent"])
    if not eq:
        if w["unit"]["kind"] != "grammar":
            if w.get("spelt_as"):
                return w["spelt_as"]    # (a) the translation's own spelling of the name
            if SOUND_NEVER_MEANING and not _name_said(w):
                return ""               # a word no source explains: never its sound as its meaning
            if w.get("said") and not w.get("as_written"):     # a name, or a word no source explains: its sound
                return w["said"][:1].upper() + w["said"][1:]
            # a name with no sound, or a word nothing explains and nothing says: as it is written, never dropped
            return " ".join(w["unit"].get("words") or ()) or w["lemma"]
        return ""
    keys = [e.get("key") for e in w["endings"]]
    names = [e.get("name") or "" for e in w["endings"]]
    verb = w.get("aux") or w.get("feats") is not None or eq.lower().startswith("to ") or w["upos"] in (
        "VERB", "AUX") or w["unit"]["kind"] in ("compound-verb", "split-verb")
    if w["unit"]["kind"] == "grammar" and not verb:
        return re.sub(r"^to ", "", eq) if gloss == "en" else eq
    core = re.sub(r"^to ", "", eq) if gloss == "en" else eq
    before = []
    if "ness" in keys and not verb and gloss in ("en", "it") and w["lemma"] not in (w["unit"].get("words") or ()):
        return _ness(gloss, core)       # کوچکی: smallness, l'essere piccolo (the ی that makes a noun)
    if _own_copula(w, eq):
        f = glossphrase.features(w["endings"])
        if f.get("tense") or f.get("evidence") or f.get("clause"):
            return _copula(gloss, w, core, f, keys, names)      # küçüktü: was small; evdeyse: if at home
    if verb:
        f = w.get("feats")
        if f is None:
            f = glossphrase.features(w["endings"])
        base = w.get("modal_base") or core
        say = bool(f.get("person")) and not w.get("has_subject") and (f.get("p") in (1, 2) or w.get("parsed"))
        if w.get("modal_base") and w.get("modal") == "want":
            return glossphrase.verb(gloss, core, f, say, _form) + " to " + w["modal_base"]
        sub = next(((e.get("key"), (e.get("name") or "").split(",")[0].split("…")[0].strip()) for e in w["endings"]
                    if e.get("key") in SUBORDINATORS), None)
        if sub and gloss in ("en", "it") and sub[1]:     # uyurken: while sleeping; sarsarak: by shaking
            g = glossphrase.Feats(f)
            if sub[0] != "as soon as":
                for k in ("person", "p", "num", "tense", "aspect", "mood", "evidence"):
                    g.pop(k, None)
                g["form"] = "gerund"
            return sub[1] + " " + glossphrase.verb(gloss, base, g, False, _form)
        return " ".join(before + [glossphrase.verb(gloss, base, f, say, _form)]).strip()
    closed = CLOSED_NO_PLURAL and (core.casefold() in STOP["en"] or core.casefold() in CLOSED_EN)
    if closed:
        pass                            # de 23.2 «Ihren» "yous", 90.6 «deren» "whos": a closed class takes no -s
    elif "plural" in keys and gloss == "en" and " " not in core:
        core = _form("en", core, "noun", {"plural"})
    elif COMPOSED_CLEAN and "plural" in keys and gloss == "en" and not set(core.casefold().split()) & STOP["en"]:
        head, _, last = core.rpartition(" ")    # (8) 103 چوب‌دستی‌های: a compound noun's plural on its last word
        core = head + " " + _form("en", last, "noun", {"plural"})
    if "indefinite" in keys:
        before.append("a" if gloss == "en" else "un")
    # the endings nearest the stem are said nearest the word: kenar-ı-na "to his edge", not "his to edge"
    for k, n in reversed(list(zip(keys, names))):
        if k in PREFIX_KEYS and n:
            before.append(n.split(",")[0].strip())
    if w.get("of") and gloss in ("en", "it"):
        before.insert(0, "of" if gloss == "en" else "di")
    return " ".join(before + [core]).strip()


def _own_copula(w, eq):
    """A word that is no verb carrying the copula's endings itself: Turkish (the keys past, reported, if on a
    piece are Turkish's; a Turkish verb's lemma ends in -mak/-mek, whatever the parse calls the word); its equivalent
    is no "to …"."""
    lemma = (w.get("lemma") or "").casefold()
    return bool(w["endings"]) and not w.get("aux") and w.get("feats") is None and w["unit"]["kind"] in (
        "suffix-chain", "word") and not eq.lower().startswith("to ") and \
        lemma[-3:] not in ("mak", "mek") and any(e.get("key") in TR_COPULA_KEYS for e in w["endings"]) and \
        " " not in lemma


TR_COPULA_KEYS = {"past", "reported", "if"}


def _copula(gloss, w, core, f, keys, names):
    """A noun's or an adjective's own copula (Turkish küçüktü, doktordu, hastaymış, evdeyse): "be" in the form its
    endings name, then the word with the endings said before it -- was small, was apparently ill, if at home."""
    import glossphrase
    pre = [n.split(",")[0].strip() for k, n in reversed(list(zip(keys, names))) if k in PREFIX_KEYS and k != "if" and n]
    rest = " ".join(pre + [core])
    say = bool(f.get("person")) and not w.get("has_subject")
    iff = f.get("clause") == "if"
    g = glossphrase.Feats({k: v for k, v in f.items() if k not in ("clause", "evidence")})
    if gloss == "it" and g.get("tense") == "past":
        g["tense"] = "imperfect"        # a state: era piccolo, never fu
    if f.get("evidence") == "reported" and gloss in ("en", "it"):
        g["tense"] = g.get("tense") or "present"
        be = glossphrase.verb(gloss, "be" if gloss == "en" else "essere", g, say, _form)
        out = be + (" apparently " if gloss == "en" else " a quanto pare ") + rest
    elif g.get("tense") or g.get("person"):
        out = glossphrase.verb(gloss, "be" if gloss == "en" else "essere", g, say, _form) + " " + rest
    else:
        out = rest
    if iff:
        out = ("if " if gloss == "en" else "se ") + out
    if out.endswith(" " + rest) and out != rest:
        w["copula_be"] = out[:-len(rest) - 1]      # what is said before the word: _learner_rules puts its
    return out                                      # modifiers after it (was very small, was a doctor)


def _verb_groups(code, gloss, variety, words, groups, ctx):
    """Each verb group's auxiliary taken into its verb, never glossed as a word: Persian شده بود (had become),
    Italian ha finito (has finished), a modal and its verb (نمی‌توانستم بخوابم, could not sleep), and Persian's
    progressive داشت … می‌کرد, which the groups do not name, by its own rule."""
    import glossphrase
    bc = languages.get_or_default(code).code.split(".")[0]
    modals = glossphrase.MODALS.get(bc, {})

    def verbish(i):
        w = words[i]
        return w.get("aux") or (w["equivalent"] or "").startswith("to ") or w["upos"] in ("VERB", "AUX") or \
            w["unit"]["kind"] in ("compound-verb", "split-verb", "suffix-chain") and \
            glossphrase.features(w["endings"]).get("tense")
    pairs, taken = [], set()
    for g in groups:
        if g.get("kind") != "verb-group":
            continue
        idx = [i for i in g.get("units") or () if i < len(words)]
        aux = [i for i in idx if words[i].get("aux") and words[i]["aux"] not in modals]
        mod = [i for i in idx if words[i].get("aux") in modals]
        main = [i for i in idx if i not in aux and i not in mod]
        main = [i for i in main if verbish(i) or bc == "it" and _is_participle(code, words[i]) or
                words[i]["upos"] in ("VERB", "AUX")]      # è stata qui: the parse's head is a predicate, no verb
        if not main and bc == "it":                       # the last auxiliary is the verb: stata, "been"
            been = [i for i in aux if clean(" ".join(words[i]["unit"].get("words") or ())).casefold() in
                    ("stato", "stata", "stati", "state")]
            if been:
                main, aux = [been[-1]], [i for i in aux if i != been[-1]]
                words[been[-1]]["aux"] = None
                words[been[-1]]["endings"] = [e for e in words[been[-1]]["endings"] if e.get("key") != "form"] + [
                    {"key": "form", "name": "perfect", "piece": "", "span": words[been[-1]]["span"]}]
        if main:
            pairs.append((main[-1], aux, mod))
            taken |= set(idx)
    # where the groups name none (no analyzer): an auxiliary or a modal and the verb just after it -- an Italian
    # participle (the dictionary's form table says so), a Persian subjunctive or a participle before بودن
    been = ("stato", "stata", "stati", "state")
    for k, w in enumerate(words):
        if k in taken or not w.get("aux"):
            continue
        if bc == "it" and w["aux"] == "essere" and k + 1 < len(words) and k + 1 not in taken and \
                clean(" ".join(words[k + 1]["unit"].get("words") or ())).casefold() in been and not (
                k + 2 < len(words) and _is_participle(code, words[k + 2])):
            b = words[k + 1]                # è stata qui: stata is the verb, "has been"
            b["aux"] = None
            b["endings"] = [e for e in b["endings"] if e.get("key") != "form"] + [
                {"key": "form", "name": "perfect", "piece": "", "span": b["span"]}]
            pairs.append((k + 1, [k], []))
            taken |= {k, k + 1}
            continue
        reach = k + (5 if w["aux"] in modals else 3)     # نمی‌تونن نقشه یا تابلو بخونن: the modal's verb further on
        for m in list(range(k + 1, min(len(words), reach))) + ([k - 1] if bc == "fa" and k else []):
            if m in taken or words[m].get("marker") is not None:
                continue
            if w["aux"] in modals and m > k + 2 and any(verbish(x) for x in range(k + 1, m)):
                break                   # another verb between: the modal's own is that one
            if words[m].get("aux") and not (bc == "it" and w["aux"] in modals and m > k and
                                             _is_infinitive(words[m])):
                continue                # può essere: an auxiliary's infinitive after a modal is the verb
            fm = glossphrase.features(words[m]["endings"])
            ok = (bc == "it" and w["aux"] not in modals and _is_participle(code, words[m])) or \
                 (w["aux"] in modals and m > k and (fm.get("mood") == "subjunctive" or fm.get("form") == "infinitive"
                                                    or bc == "it" and _is_infinitive(words[m]))) or \
                 (bc == "fa" and w["aux"] not in modals and m == k - 1 and (fm.get("aspect") == "perfect" or
                  _a_bare_participle(words[m])))
            if ok:
                pairs.append((m, [] if w["aux"] in modals else [k], [k] if w["aux"] in modals else []))
                taken |= {k, m}
                break
    for (m, aux, mod) in pairs:
        w = words[m]
        if bc == "it" and not (w["equivalent"] or "").startswith("to "):
            _participle_verb(code, gloss, variety, w, ctx)
        f = glossphrase.features(w["endings"])
        if bc == "fa" and aux and _a_bare_participle(w):
            f["aspect"] = "perfect"     # برخاسته بود: the participle and بود, had stood up
        for a in aux:
            fa = glossphrase.features(words[a]["endings"])
            if bc == "it" and any(clean(" ".join(words[x]["unit"].get("words") or ())).casefold() in
                                  ("stato", "stata", "stati", "state") for x in aux) and words[a].get("aux") == "essere":
                f.setdefault("aspect", "perfect")     # è stata scritta: essere, stato and the participle
            if bc == "it" and words[a].get("aux") == "essere" and _own_aux(code, w["lemma"]) == "avere":
                # fu licenziato: essere and the participle of a verb whose own auxiliary is avere is a passive
                perfect = any(clean(" ".join(words[x]["unit"].get("words") or ())).casefold() in
                              ("stato", "stata", "stati", "state") for x in aux)
                if clean(" ".join(words[a]["unit"].get("words") or ())).casefold() in ("stato", "stata", "stati",
                                                                                       "state"):
                    words[a]["absorbed"] = m
                    continue
                f = glossphrase.Feats({k: v for k, v in f.items() if k not in ("aspect", "form", "tense")})
                f.update(voice="passive", tense=fa.get("tense") or "present")
                if perfect:
                    f["aspect"] = "perfect"
                for x in ("person", "p", "num"):
                    if fa.get(x) and not f.get(x):
                        f[x] = fa[x]
            else:
                f = glossphrase.combine(f, fa, bc)
            words[a]["absorbed"] = m
            w["has_subject"] = w.get("has_subject") or words[a].get("has_subject")
            w["parsed"] = w.get("parsed") or words[a].get("parsed")
        w["feats"] = f
        for k in mod:                   # the modal says the verb: "could not sleep", "wanted to go"
            mw = words[k]
            mw["modal"] = modals[mw["aux"]]
            mw["feats"] = glossphrase.features(mw["endings"])
            if mw["modal"] in ("can", "must"):
                mw["feats"]["able" if mw["modal"] == "can" else "modal"] = (
                    "cannot" if mw["feats"].get("negative") and mw["modal"] == "can" else mw["modal"])
                if mw["modal"] == "can":
                    mw["feats"]["negative"] = False
            for x in ("person", "p", "num"):       # نمی‌توانستم بخوابم: the person is the verb's
                if not mw["feats"].get(x) and f.get(x):
                    mw["feats"][x] = f[x]
            mw["modal_base"] = re.sub(r"^to ", "", clean(w["equivalent"])) if gloss == "en" else clean(
                w["equivalent"])
            w["absorbed"] = k
    if bc == "it" and gloss == "en":    # an infinitive: "to eat", "…ing" after di (finito di mangiare)
        for k, w in enumerate(words):
            if w.get("absorbed") is not None or w.get("aux") or not (w["equivalent"] or "").startswith("to ") or \
                    not _is_infinitive(w) or glossphrase.features(w["endings"]).get("person"):
                continue
            prev = words[k - 1] if k else None
            f = glossphrase.Feats(form="infinitive")
            if prev is not None and prev.get("marker") in ("of", "to"):
                if prev["marker"] == "of":
                    f = glossphrase.Feats(form="gerund")
                prev["absorbed"] = k
            w["feats"] = f
    for k, w in enumerate(words):       # داشت … می‌کرد: the progressive
        if w.get("absorbed") is not None or w["lemma"] not in glossphrase.PROGRESSIVE.get(bc, ()):
            continue
        fa = glossphrase.features(w["endings"])
        if fa.get("tense") == "past-continuous" or fa.get("aspect") == "progressive":
            continue                    # می‌داشتم is داشتن itself, never the progressive's (which has no می-)
        for m in range(k + 1, min(len(words), k + 6)):
            fm = glossphrase.features(words[m]["endings"])
            if fm.get("aspect") == "progressive" and words[m].get("absorbed") is None and fa.get("person") in (
                    fm.get("person"), None):       # units name the progressive on the verb itself: داشتن is nothing
                fm.setdefault("tense", "past" if fa.get("tense") == "past" and not fm.get("person") else "present")
                words[m]["feats"] = fm
                w["absorbed"] = m
                break
            if fm.get("person") and fa.get("person") in (fm.get("person"), None) and (
                    fm.get("tense") == "past-continuous" or fm.get("aspect") == "perfect" and fa.get("tense") ==
                    "past" or fm.get("tense") == "present"):
                fm["aspect"] = "progressive"
                # the main verb's tense decides (دارن … می‌کنن: present, whatever the endings say of دارن)
                fm["tense"] = "present" if fm.get("tense") == "present" else "past"
                words[m]["feats"] = fm
                w["absorbed"] = m
                break
    for k, w in enumerate(words):       # खा रहा हूँ: रहना after a progressive verb is that progressive
        if w.get("absorbed") is not None or w["lemma"] not in glossphrase.PROGRESSIVE_AFTER.get(bc, ()):
            continue
        for m in range(k - 1, max(-1, k - 3), -1):
            if words[m].get("absorbed") is None and \
                    glossphrase.features(words[m]["endings"]).get("aspect") == "progressive":
                w["absorbed"] = m
                break
    _romance_verbs(bc, words)
    _negation(bc, words)
    # a subject the sentence says before the verb is not said again by the verb (من … رفتم: "I went", not "I I went")
    pron = {"I", "you", "he/she", "we", "they", "he", "she"}
    for m, w in enumerate(words):
        if w.get("absorbed") is not None:
            continue
        for k in range(m):
            x = words[k]
            objectish = (x.get("deprel") or "").split(":")[0] in ("obj", "iobj", "obl") or \
                any(e.get("key") in TR_CASE_KEYS for e in x["endings"])
            if x.get("marker") in pron and not objectish or x["evidence"]["chose"] == "name" and x.get(
                    "deprel", "").startswith("nsubj") or (x.get("deprel") or "").startswith("nsubj"):
                w["has_subject"] = True
                break
    return words


def _participle_of(c, word):
    """The Italian verb a past participle is a form of (finito: finire; andata: andare; scritta: scrivere), by the
    form table, its masculine singular (the table writes andàto, scritto), or the regular endings checked against
    the dictionary's verbs -> the verb or ''."""
    word = word.casefold()
    cands = [word]
    if word[-1:] in ("a", "i", "e"):
        cands.append(word[:-1] + "o")
    for x in cands:
        row = c.execute("SELECT e.headword FROM form f JOIN entry e ON e.id = f.entry_id WHERE f.form = ? AND "
                        "f.note LIKE '%participle%' AND f.note LIKE '%past%' AND e.pos = 'verb' LIMIT 1",
                        (x,)).fetchone()
        if row:
            return row[0]
    m = re.match(r"(.+)(at|ut|it)[oaie]$", word)
    if m:
        verb = m.group(1) + {"at": "are", "ut": "ere", "it": "ire"}[m.group(2)]
        if c.execute("SELECT 1 FROM entry WHERE headword = ? AND pos = 'verb' LIMIT 1", (verb,)).fetchone():
            return verb
    return ""


def _is_participle(code, w):
    import lookup
    c = lookup._conn(code)
    word = (" ".join(w["unit"].get("words") or ()) or w["lemma"]).casefold()
    return bool(c is not None and _participle_of(c, word))


def _own_aux(code, lemma):
    """An Italian verb's own auxiliary by its dictionary (andare: essere, licenziare: avere), or ''."""
    import lookup
    c = lookup._conn(code)
    if c is None:
        return ""
    rows = c.execute("SELECT f.form FROM form f JOIN entry e ON e.id = f.entry_id WHERE e.headword = ? AND "
                     "e.pos = 'verb' AND f.note LIKE '%auxiliary%'", (lemma,)).fetchall()
    got = {"essere" if _unaccent(r[0]).startswith("ess") else "avere" for r in rows}
    return "avere" if got == {"avere"} else "essere" if "essere" in got else ""     # iniziare takes both: essere


def _is_infinitive(w):
    word = (" ".join(w["unit"].get("words") or ()) or w["lemma"]).casefold()
    return bool(re.search(r"(are|ere|ire|rre)$", word))


def _participle_verb(code, gloss, variety, w, ctx):
    """An Italian past participle the units read as its own lemma (finito): the verb it is a form of, by the
    language's dictionary's form table, and that verb's chosen meaning."""
    import lookup
    c = lookup._conn(code)
    if c is None:
        return
    word = (" ".join(w["unit"].get("words") or ()) or w["lemma"]).casefold()
    verb = _participle_of(c, word)
    if not verb:
        return
    u = dict(w["unit"], lemma=verb, kind="word", entry=None)
    v, _end = _choose(code, gloss, variety, u, ctx)
    if v["equivalent"]:
        for k in ("lemma", "equivalent", "sense", "alts", "how", "evidence"):
            w[k] = v[k]


EDGE_WORDS = True
TWO_TRANSLATORS = True     # a second translator's translation as a span's witness (docs/glossing.md): measured
# the small words of the learner's language an ending's key carries (the endings' own names say the rest)
CARRY_KEYS = {"en": {"to": {"to", "into", "onto", "toward", "towards"}, "in": {"in", "at", "on", "inside", "into"},
                     "in-ar": {"in", "at"}, "from": {"from", "out", "than", "since"}, "with": {"with", "by"},
                     "his or object": {"his", "her", "its", "him", "it"}, "which is": {"which", "that", "who", "whom"},
                     "who": {"who", "that", "which"}, "while": {"while", "as", "when"}, "when": {"when", "as"},
                     "obj-me": {"me"}, "obj-him": {"him", "her", "it"}, "obj-us": {"us"}, "obj-them": {"them"},
                     "obj-you": {"you"}, "obj-you-pl": {"you"}, "if": {"if"}, "and then": {"and", "then"}}}
GRAMMAR_CARRY = {"en": {"که": {"that", "which", "who", "whom", "when"}, "ki": {"that"}, "कि": {"that"},
                        "و": {"and"}, "ve": {"and"}, "را": set()}}


def _carries(gloss, words, idxs):
    """The small words of the learner's language the words `idxs` carry: their endings' names and keys, their
    grammar words' meanings, the object forms of their pronouns."""
    out = set()
    keys = CARRY_KEYS.get(gloss, {})
    small = _stop(gloss) | PREPOSITIONS.get(gloss, set()) | SMALL_WORDS.get(gloss, set())
    for i in idxs:
        w = words[i]
        if w.get("absorbed") is not None:
            continue
        for e in w.get("endings") or ():
            out |= keys.get(e.get("key") or "", set())
            out |= {t for t in re.findall(r"\w+", (e.get("name") or "").casefold()) if t in small}
        if w["unit"]["kind"] == "grammar":
            txt = " ".join(w["unit"].get("words") or ()) or w.get("lemma") or ""
            out |= GRAMMAR_CARRY.get(gloss, {}).get(txt, set())
            out |= {t for t in re.findall(r"\w+", clean(w["equivalent"] or "").casefold()) if t in small}
            o = OBJECT_FORM.get(gloss, {}).get(clean(w["equivalent"] or w.get("marker") or ""))
            if w.get("upos") == "PRON" and o and ((w.get("deprel") or "").split(":")[0] in ("obj", "iobj", "obl") or
                                                  any(e.get("key") in TR_CASE_KEYS for e in w.get("endings") or ())):
                out |= set(o.casefold().split("/")) | {"it"}     # onu: him, her, it
    return out


SMALL_WORDS = {"en": {"like", "as", "of", "to", "for", "from", "by", "at", "with", "about", "than", "a", "an", "the"},
               "it": {"come", "di", "a", "da", "per", "con", "su", "il", "la", "lo", "un", "una"}}
SUB_WORDS = {"en": ("while", "by", "without", "when", "as soon as"), "it": ("mentre", "senza", "quando", "appena")}
SUBORDINATORS = ("while", "by", "without", "when", "as soon as")     # a converb's ending said before the verb
def _negation(bc, words):
    """Ne touche pas, no és, non paga: the negation's words beside a finite verb make it negative and say nothing
    (glossphrase.NEG_BEFORE / NEG_AFTER); a clitic may stand between (ne le touche pas)."""
    import glossphrase
    before, after = glossphrase.NEG_BEFORE.get(bc, set()), glossphrase.NEG_AFTER.get(bc, set())
    if not (before or after):
        return

    def said(x):
        ws = (x["unit"].get("words") or [x["lemma"]])
        return ws[0].casefold() if len(ws) == 1 else ""
    for m, w in enumerate(words):
        if w.get("absorbed") is not None or w.get("marker") is not None or not _verbish(w):
            continue
        f = glossphrase.features(w["endings"])
        if not (w["equivalent"] or "").startswith("to ") and not w.get("aux"):
            continue                    # "it is" (c'est): no verb's form to make negative
        if not (f.get("person") or f.get("tense") or w.get("aux")) and said(w) in ("", w["lemma"].casefold()):
            continue                    # an infinitive (no tenir res): its negation stays a word
        between = lambda k: all(words[x]["unit"].get("kind") == "grammar" or words[x]["upos"] == "PRON" or
                                words[x].get("absorbed") == m for x in range(k + 1, m))
        neg = [k for k in range(max(0, m - 4), m) if words[k].get("absorbed") is None and
               said(words[k]) in before | after and between(k)]       # n'a pas fait: both before the participle
        post = [k for k in range(m + 1, min(len(words), m + 3)) if words[k].get("absorbed") is None and
                said(words[k]) in after]
        if not (neg or post):
            continue
        if any(said(words[k]) in glossphrase.NEVER_AFTER.get(bc, ()) for k in range(m + 1, min(len(words), m + 4))):
            continue                    # non ascolta mai: "never", as before
        for k in neg + post[:1]:
            words[k]["absorbed"] = m
        f = glossphrase.Feats(dict(w.get("feats") or f))
        if w.get("modal") == "can" or f.get("able") == "can" or glossphrase.MODALS.get(bc, {}).get(w["lemma"]) == "can":
            f["able"], f["negative"] = "cannot", False      # non può: cannot, never "does not can"
        else:
            f["negative"] = True
        w["feats"] = f


def _romance_verbs(bc, words):
    """Catalan's va enviar (sent) and the Romance perfect a fait (has done), where the units name no ending on the
    infinitive or the participle: the auxiliary's person and tense go to the main verb, the auxiliary says nothing."""
    import glossphrase
    go, perf = glossphrase.GO_PAST.get(bc, set()), glossphrase.PERFECT_AUX.get(bc, set())
    if not (go or perf):
        return

    def said(x):
        ws = (x["unit"].get("words") or [x["lemma"]])
        return ws[0].casefold() if len(ws) == 1 else ""
    for k, a in enumerate(words):
        if a.get("absorbed") is not None or a["lemma"] not in go | perf:
            continue
        fa = glossphrase.features(a["endings"])
        if not fa.get("person") and not fa.get("tense"):
            continue
        for m in range(k + 1, min(len(words), k + 3)):
            v = words[m]
            if v.get("absorbed") is not None or not (v["equivalent"] or "").startswith("to ") or \
                    glossphrase.features(v["endings"]).get("person"):
                if v["upos"] in ("ADV", "PRON") or v["unit"].get("kind") == "grammar":
                    continue            # a clitic or an adverb between (n'a pas fait, li va dir)
                break
            infinitive = said(v) == v["lemma"].casefold()
            f = glossphrase.Feats(dict(glossphrase.features(v["endings"])))
            for x in ("person", "p", "num"):
                if fa.get(x):
                    f[x] = fa[x]
            if a["lemma"] in go and infinitive and fa.get("tense") in ("present", "past"):
                # va morir: the units name va "3sg present" or, knowing the periphrasis, "3sg past"
                f["tense"] = "past"
            elif a["lemma"] in perf and not infinitive:
                f["aspect"] = "perfect"
                f["tense"] = "past" if fa.get("tense") in ("past", "imperfect") else "present"
            else:
                break
            if fa.get("negative"):
                f["negative"] = True
            v["feats"] = f
            a["absorbed"] = m
            break


def _ordered(mine, words, groups):
    """The chunk's words in the order the learner's language says them: an ezafe group (X-e Y) is said "Y X" where
    every qualifier is an adjective (xāne-ye bozorg, big house), "X of Y" otherwise (sar-e miz, the head of the table:
    the head's ezafe ending already names "of")."""
    order = list(mine)
    for g in groups:
        if g.get("kind") != "ezafe":
            continue
        idx = [i for i in g.get("units") or () if i in mine]
        if len(idx) < 2:
            continue
        head, quals = idx[0], idx[1:]
        adj = all((words[q]["upos"] == "ADJ") or ((words[q]["sense"] or {}).get("source") and
                                                  (words[q]["unit"].get("sort") == "adj")) for q in quals)
        if adj:
            at = order.index(head)
            for q in quals:
                order.remove(q)
            for k, q in enumerate(reversed(quals)):
                order.insert(at, q)
        else:
            for q in quals:
                words[q]["of"] = True
            words[head]["ezafe_of"] = True
    return order


POSSESSIVE_KEYS = ("my", "your", "his", "our", "your-pl", "their")
POSSESSIVE_FORM = {"en": {"I": "my", "me": "my", "you": "your", "he/she": "his/her", "we": "our", "they": "their"}}
PARTICLES = {"en": {"out", "up", "down", "away", "off", "back", "of", "to", "from", "with", "for", "at", "by"}}
PREPOSITIONS = {"en": {"on", "onto", "in", "into", "over", "under", "behind", "before", "after", "near", "beside",
                       "inside", "above", "below", "between", "among", "across", "around", "against", "through"}}
TR_CASE_KEYS = {"object", "to", "from", "in", "with"}     # a pronoun's own case (onu, ona, ondan, onda, onunla)
OBJECT_FORM = {"en": {"I": "me", "he/she": "him/her", "he": "him", "she": "her", "we": "us", "they": "them"}}
REFLEXIVE = {"en": {"my": "myself", "your": "yourself", "his": "himself/herself", "our": "ourselves",
                    "your-pl": "yourselves", "their": "themselves"}}
REFLEXIVE_LEMMA = {"fa": {"خود", "خویش", "خویشتن"}}
GENITIVE_FIRST = {"tr"}          # yalağın taşı, dere kenarı: the owner first, the owned with its own -(s)I
DETERMINERS = {"en": {"a", "an", "the", "this", "that", "these", "those", "all", "every", "each", "some", "any", "no",
                      "one", "two", "three", "my", "your", "his", "her", "its", "our", "their", "his/her", "of",
                      "other", "another", "same", "that same", "such", "which", "what", "whose", "many", "few"}}


def _core_with_the(gloss, w, drop=()):
    """Word w as _phrase says it, `drop` endings left out, with "the" before its own word (after the endings said
    before it: to the stone) -- English only; else as said."""
    w2 = dict(w, endings=[e for e in w["endings"] if e.get("key") not in drop], of=False)
    said = _phrase(gloss, w2)
    if gloss != "en":
        return said
    core = _phrase(gloss, dict(w2, endings=[e for e in w2["endings"] if e.get("key") not in PREFIX_KEYS]))
    if not core or not said.endswith(core):
        return said
    pre = said[:-len(core)].split()
    if any(x.casefold() in DETERMINERS["en"] for x in pre) or core.split()[0].casefold() in DETERMINERS["en"]:
        return said
    return " ".join(pre + ["the", core])


def _poss_word(w):
    for e in w["endings"]:
        if e.get("key") in POSSESSIVE_KEYS and e.get("name"):
            return e["key"], e["name"].split(",")[0].strip()
    return None, ""


ARTICLELESS = {"fa", "tr", "hi", "ja", "zh", "ko"}     # the sources that say no article: English's is added
NO_ARTICLE = {"something", "anything", "nothing", "everything", "someone", "anyone", "everyone", "nobody",
              "somebody", "anybody", "everybody", "hundred", "thousand", "million", "all", "both", "each", "much",
              "many", "few", "some", "lot", "plenty", "home", "god", "night", "day", "morning", "evening", "today"}
MASCULINE = {"he", "him", "his", "himself"}
FEMININE = {"she", "her", "hers", "herself"}


def _third_person(en, translation, clitic):
    """he/she, him/her, his/her as the translation says them, where it says the one only (Persian and Turkish say
    neither); a possessive clitic's "his" too ("-aš" is his or her)."""
    t = set(re.findall(r"[a-z]+", translation.casefold()))
    m, f = bool(t & MASCULINE), bool(t & FEMININE)
    if m == f:
        return en
    pick = 0 if m else 1
    en = re.sub(r"\b(he/she|him/her|his/her|himself/herself)\b", lambda x: x.group(1).split("/")[pick], en)
    if clitic and f:
        en = re.sub(r"\bhis\b", "her", en)
    return en


def _learner_rules(code, gloss, order, words, said):
    """What composes the phrase in the learner's order, beyond each word's own form -> the order (said changed in
    place): a name's "of" in an ezafe (the table of Slytherin); "the" on the head an "of" follows; a possessive
    compound in the order English says it (yalağın taşına: to the stone of the trough); a pronoun after a
    preposition or marked as the object in its object form (between me, for them); خودم as myself; one possessive
    over a coordination (خاله و شوهرخاله‌ش: his aunt and …); and a word nothing reads (no meaning, no name) left out
    -- marked `unread`, which makes the chunk weak -- never printed in its letters as if it were English."""
    bc = languages.get_or_default(code).code.split(".")[0]
    L = languages.get_or_default(code)
    order = list(order)

    def text(i):
        return " ".join(words[i]["unit"].get("words") or ()) or words[i]["lemma"]

    def name_like(w):
        if w["evidence"]["chose"] == "name" or w["unit"]["kind"] == "name" or w.get("named"):
            return True
        t = " ".join(w["unit"].get("words") or ())
        first = w is words[0] or w is next((x for x in words if x["unit"]["kind"] != "grammar"), None)
        return bool(t) and not first and t[:1].isupper() and t[:1] != t[:1].lower()  # a capital: Kuşpalazı, not
                                                                                     # the sentence's first word
    for i in order:                     # a word nothing reads
        w = words[i]
        if not w["equivalent"] and w["unit"]["kind"] != "grammar" and w.get("marker") is None and \
                w.get("absorbed") is None and not name_like(w) and said.get(i):
            w["unread"] = True
            # NAME_NO_DROP: never left out; its own sound, plain, stands in its place (a name of a sign has its
            # capital by _phrase); with no sound it is left out as before
            if SOUND_NEVER_MEANING and not w.get("spelt_as") and not (w.get("as_written") and
                                                                      _one_script(code, gloss)):
                said[i] = ""            # fa 105 «godihā», en-fa «ˈʤɛnərəsli»: a word's sound is no meaning; the
                continue                # chunk stays composed (the writer is asked), else says nothing for it
            said[i] = w["spelt_as"] if w.get("spelt_as") else \
                (text(i) if w.get("as_written") and w.get("said") else (w.get("said") or "").casefold()) \
                if NAMES and NAME_NO_DROP else ""     # with no sound it is left out, as before
    for i in order:                     # a name in an ezafe: "of" as a word with a meaning has it
        w = words[i]
        if w.get("of") and said.get(i) and not w["equivalent"] and w["unit"]["kind"] != "grammar" and \
                gloss in ("en", "it") and not said[i].startswith(("of ", "di ")):
            said[i] = ("of " if gloss == "en" else "di ") + re.sub(r"['’]s$", "", said[i])
    for i in order:                     # a word's own copula: what modifies the word after "be" (çok küçüktü:
        be = words[i].get("copula_be")  # was very small; bir doktordu: was a doctor)
        if not be or not said.get(i, "").startswith(be + " "):
            continue
        mods, j = [], i - 1
        while j >= 0 and said.get(j) and words[j]["upos"] in ("ADV", "DET", "NUM", "ADJ") and \
                (words[j]["upos"] == "ADV" or words[j].get("deprel") in ("advmod", "det", "amod", "nummod", None)) and \
                (words[j]["upos"] != "NUM" or words[j]["lemma"] == "bir"):
            mods.insert(0, j)
            j -= 1
        if mods:
            said[i] = be + " " + " ".join(said[k] for k in mods) + said[i][len(be):]
            for k in mods:
                said[k] = ""
    seq = [i for i in order if said.get(i)]
    for n, i in enumerate(seq[1:], 1):  # a pronoun in an ezafe is the head's possessive: چاشت مرا, my lunch
        h, w = words[seq[n - 1]], words[i]
        bare = re.sub(r"^(of|di) ", "", said[i])
        if h.get("ezafe_of") and w.get("of") and bare in POSSESSIVE_FORM.get(gloss, {}) and \
                (w["upos"] == "PRON" or w["unit"]["kind"] == "grammar" or not w["equivalent"]) and \
                not _poss_word(h)[0]:
            said[seq[n - 1]] = POSSESSIVE_FORM[gloss][bare] + " " + said[seq[n - 1]]
            said[i] = ""
            h["ezafe_of"] = False
    if gloss == "en":                   # the head an "of" follows: the table of Slytherin
        for n, i in enumerate(order):
            w = words[i]
            if w.get("ezafe_of") and w["equivalent"] and not _poss_word(w)[0] and \
                    "indefinite" not in [e.get("key") for e in w["endings"]] and not _verbish(w):
                prev = [k for k in order[:n] if said.get(k)]
                if prev and said[prev[-1]].split()[-1].casefold() in DETERMINERS["en"]:
                    continue
                said[i] = _core_with_the(gloss, w)
                w["shaped"] = True
    if gloss == "en" and bc in ARTICLELESS:  # a bare subject or a marked object is a known one: the doctor came, I opened
        for n, i in enumerate(order):   # the door, the book (obj.)
            w = words[i]
            nxt = next((words[k] for k in order[n + 1:] if said.get(k) or words[k].get("marker")), None)
            marked = "object" in [e.get("key") for e in w["endings"]] or (nxt is not None and
                                                                          nxt.get("marker") == "(obj.)")
            if w["upos"] != "NOUN" or not w["equivalent"] or name_like(w) or _verbish(w) or w.get("shaped") or \
                    clean(w["equivalent"]).split()[0].casefold() in NO_ARTICLE or \
                    not ((w.get("deprel") or "").startswith("nsubj") or marked) or \
                    set(e.get("key") for e in w["endings"]) & {"indefinite", "ezafe", "of", *POSSESSIVE_KEYS}:
                continue
            prev = [k for k in order[:n] if said.get(k)]
            if prev and (words[prev[-1]]["upos"] in ("ADJ", "NUM", "DET") or
                         said[prev[-1]].split()[-1].casefold() in DETERMINERS["en"]):
                continue
            said[i] = _core_with_the(gloss, w)
    if bc in GENITIVE_FIRST and gloss in ("en", "it"):
        n = 0
        while n + 1 < len(order):
            a, b = order[n], order[n + 1]
            wa, wb = words[a], words[b]
            ka = [e.get("key") for e in wa["endings"]]
            kb = [e.get("key") for e in wb["endings"]]
            # the owned word carries its own -(s)I (taşı-na, kenar-ı-na): without it there is no compound
            owner = ("of" in ka or wa["upos"] in ("NOUN", "PROPN") and wa["equivalent"] and
                     not set(ka) & set(PREFIX_KEYS)) and ("its" in kb or "compound" in kb)
            if owner and said.get(a) and said.get(b) and wb["equivalent"] and not _verbish(wb) and \
                    wb["unit"]["kind"] != "grammar" and not _verbish(wa):
                own = re.sub(r"['’]s$", "", re.sub(r"^(of|di) ", "", said[a]))
                if gloss == "en" and not _poss_word(wa)[0] and not name_like(wa) and \
                        own.split()[0].casefold() not in DETERMINERS["en"]:
                    own = "the " + own
                core = clean(wb["equivalent"])
                if core.casefold() in PREPOSITIONS.get(gloss, ()):
                    said[b] = core + " " + own              # üstüne: onto the animal
                else:
                    said[b] = _core_with_the(gloss, wb, drop=("its", "compound")) + (
                        " of " if gloss == "en" else " di ") + own
                said[a] = ""                # said inside its owned word, so no borrowing takes it apart
                wb["shaped"] = True
                n += 2
                continue
            n += 1
    seq = [i for i in order if said.get(i) or words[i].get("unread") or words[i].get("label")]
    # a dropped word still stands between; را unsaid in the meaning line (8) still makes او "him" (89)
    for n, i in enumerate(seq):
        w = words[i]
        if not said.get(i):
            continue
        if gloss in REFLEXIVE and w["lemma"] in REFLEXIVE_LEMMA.get(bc, ()):
            key, _ = _poss_word(w)
            if key:
                said[i] = REFLEXIVE[gloss][key]
                continue
        obj = OBJECT_FORM.get(gloss, {})
        if said[i] in obj and (w["upos"] in ("PRON", "") or w["unit"]["kind"] == "grammar"):
            prev = words[seq[n - 1]] if n else None
            nxt = words[seq[n + 1]] if n + 1 < len(seq) else None
            k = order.index(i) if i in order else -1    # a word that says nothing still stands between: «او
            if 0 <= k < len(order) - 1:                 # گلبپخ را»: را is گلبپخ's, never او's (SOUND_NEVER_MEANING)
                nxt = words[order[k + 1]]
            case = [e.get("name", "").split(",")[0].strip() for e in w["endings"] if e.get("key") in TR_CASE_KEYS]
            if (prev is not None and (prev["upos"] == "ADP" or (prev.get("deprel") or "") == "case") and
                    not _verbish(prev)) or (nxt is not None and nxt.get("marker") == "(obj.)") or case or \
                    w.get("parse_object"):
                said[i] = obj[said[i]]
                pre = [c for c in case if c and c != "object"]
                if pre:
                    said[i] = pre[0] + " " + said[i]       # ona: to him/her; onu: him/her
    for n in range(len(seq) - 2):       # one possessive over a coordination: his aunt and uncle
        a, c, b = seq[n], seq[n + 1], seq[n + 2]
        if not (said.get(a) and said.get(b) and said.get(c)):
            continue
        if words[c]["upos"] != "CCONJ" or words[a]["upos"] not in ("NOUN", "PROPN") or _poss_word(words[a])[0]:
            continue
        key, poss = _poss_word(words[b])
        if not key or (words[b].get("deprel") or "") != "conj" or not words[a]["equivalent"]:
            continue
        if said[b].startswith(poss + " "):
            said[b] = said[b][len(poss) + 1:]
            if not said[a].split()[0] == poss:
                said[a] = poss + " " + said[a]
    return order


# The vocabulary line's meaning (fa-en, two readers 2026-12-23): the sense the chunk's own gloss used, when the word's
# sources list it (زود "soon" in "and soon", never "early"); a verb's line its dictionary form (اشتباه کردن "to make a
# mistake", خارج شدن "to leave", never the phrase's inflected "wrong", "left").  Never a word no source gives.
VOC_SENSE = True
VOC_DICT_FORM = True
_VOC_SKIP = {"a", "an", "the", "of", "to", "and", "or", "in", "on", "at", "for", "by", "with", "my", "your", "his",
             "her", "its", "our", "their", "it", "is", "be", "he", "she", "they", "we", "you", "i", "not", "no"}


def _words_of(text):
    return re.findall(r"[a-z0-9']+", clean(text or "").casefold())


def _holds(toks, sub):
    return bool(sub) and any(toks[k:k + len(sub)] == sub for k in range(len(toks) - len(sub) + 1))


def _listed_meanings(code, gloss, w, variety=None):
    """Every meaning the word's sources give, in the lexicon's order, then the word's own chosen and other meanings."""
    import glosslexicon
    out = []
    try:
        for s in glosslexicon.senses(code, gloss, w["lemma"], variety):
            out += [e["text"] for e in s["equivalents"]]
    except Exception:
        pass
    out += [w["equivalent"]] + [a.get("equivalent") or "" for a in w.get("alts") or ()]
    return [x for k, x in enumerate(out) if x and x not in out[:k]]


def _voc_meaning(gloss, w, en, others, listed, en_lemma=None):
    """The meaning the word's vocabulary line shows: its chosen equivalent, or the sense the gloss `en` used among
    `listed` (VOC_SENSE), or a verb's dictionary form (VOC_DICT_FORM, English only)."""
    eq = clean(w["equivalent"])
    if gloss != "en":
        return eq
    verb = w["unit"]["kind"] in ("compound-verb", "split-verb") or w["upos"] in ("VERB", "AUX")
    if verb:
        if not VOC_DICT_FORM or eq.startswith("to ") or not eq:
            return eq
        if en_lemma is None:
            import glosslexicon
            en_lemma = lambda t: glosslexicon._corpus_lemma("en", t, ("verb",))
        first, _, rest = eq.partition(" ")
        lem = en_lemma(first) or first
        base = ("to " + lem + (" " + rest if rest else ""))
        cl = [clean(x) for x in listed]
        if "to " + eq in cl:
            return "to " + eq
        if base in cl:
            return base
        to = next((x for x in cl if x.startswith("to ")), None)
        if to:
            return to
        return base if lem.casefold() != first.casefold() else eq
    if not VOC_SENSE:
        return eq
    toks = _words_of(en)
    if _holds(toks, [t for t in _words_of(eq) if t not in ("to",)]):
        return eq
    taken = [_words_of(o) for o in others]
    best = None
    for x in listed:
        xs = [t for t in _words_of(x) if t not in ("to",)]
        if not xs or (len(xs) == 1 and (xs[0] in _VOC_SKIP or len(xs[0]) < 3)) or xs in taken:
            continue
        if _holds(toks, xs) and (best is None or len(xs) > len(best[1])):
            best = (clean(x), xs)
    return best[0] if best else eq


# A span with no content word over a chunk with a content unit (fa-en 49: NLLB's "It's 11 o'clock in the morning."
# gave «راه می‌افته.» the span "it's.", the chunk holding راه افتادن): the second translator's span where it says a
# content word, else the composed gloss (which the writing level may write).  English only: the function words are
# English's.
EMPTY_SPAN_GUARD = True
_EN_FUNCTION = set("""a an the of to and or in on at for by with from as is are was were be been being am it its it's
that this these those there here he she they we you i me him her them us my your his our their not no do does did
have has had will would shall should can could may might must so but if then than too very just also up out off over
into onto about what which who whom whose when where why how all some any each both either neither one 's s
he's she's that's there's i'm you're we're they're""".split())


def _span_content(text):
    """The words of an English span that are not function words (_EN_FUNCTION)."""
    return [t for t in re.findall(r"[a-z]+(?:'[a-z]+)?", (text or "").casefold()) if t not in _EN_FUNCTION]


def _empty_span(gloss, en, got2, words, mine):
    """None where the span may stand; "second" or "composed" where it says no content word and the chunk holds a unit
    with a meaning (not a grammar word)."""
    if not EMPTY_SPAN_GUARD or gloss != "en" or _span_content(en):
        return None
    if not any(words[i].get("equivalent") and words[i]["unit"].get("kind") != "grammar" for i in mine):
        return None
    return "second" if got2 and _span_content(got2) else "composed"


EN_SOUND = True     # English as the text: its sound line and head sounds from en.db's IPA (sound's aab88c5a)


def _joined(parts):
    """A composed gloss's parts joined by spaces; a part ending in an apostrophe joins the next (l'homme, dell'anno)."""
    out = ""
    for k, x in enumerate(parts):
        if k and not (EN_AGREE_SEAM and out.endswith(("'", "’"))):
            out += " "
        out += x
    return out


def _one_script(code, gloss):
    """Do the source and the gloss write the same script (English into Turkish; not English into Persian)?"""
    a = languages.get_or_default(code).script
    return bool(a) and a == languages.get_or_default(gloss).script


def _says_sound(code):
    """Does the chunk's line and the vocabulary say how the word sounds: a language with a transliteration, and
    English as the text under EN_SOUND."""
    L = languages.get_or_default(code)
    return bool(L.require_tr) or (EN_SOUND and L.code.split(".")[0] == "en")


def _word_sound(code, w):
    """The sound of the word's head in its vocabulary entry: the one the chunk's line said (glosssound.head_sound:
    سرم sar-am gives سر sar, never the dictionary's sirr), else the dictionary's head sound -- the same for the
    vocabulary line and a tap on the word."""
    import glosssound
    got = ""
    if hasattr(glosssound, "head_sound"):
        got = glosssound.head_sound(code, w["lemma"], w.get("said") or "", " ".join(w["unit"].get("words") or ()))
    return got or _head_sound(code, w["lemma"], _bilingual_id(w))


def _voc(code, w, sound, meaning=None):
    """One unit's \\dw line: the lemma, how the lemma is said (a language with a transliteration), its meaning, and the
    endings named after it -- '' for a grammar word, a name, or a word nothing explained."""
    import texesc
    if w["unit"]["kind"] == "grammar" or not w["equivalent"] or w.get("grammar_word"):
        return ""
    esc = getattr(texesc, "escape", None) or (lambda s: s)
    head = w["lemma"]
    said = sound if _says_sound(code) else ""
    line = "\\dw{%s}{%s} %s" % (head, said, esc(meaning or clean(w["equivalent"])))
    for e in w["endings"]:
        lab = (e.get("label") or e.get("piece") or "").strip()
        if lab and e.get("name") and e.get("key") not in ("form",):
            line += "; \\textit{%s} %s" % (esc(lab if lab.startswith("-") else "-" + lab), esc(e["name"]))
        elif e.get("key") == "form" and e.get("name") and _a_verb_meaning(w):
            line += " (%s)" % esc(e["name"])   # درود greeting: a noun's meaning names no verb's form
    return line


IT_INFINITIVE = re.compile(r"(are|ere|ire|rre)(si)?\b")


def _a_verb_meaning(w):
    """Is the word's chosen meaning a verb's: its unit a verb's, its sense a verb's, or its equivalent a verb (to …;
    an Italian infinitive)?"""
    if w["unit"]["kind"] in ("compound-verb", "split-verb") or w.get("feats") is not None or w["upos"] in (
            "VERB", "AUX"):
        return True
    pos = ((w.get("sense") or {}).get("pos") or "").lower()
    if pos:
        return pos.startswith("verb")
    eq = clean(w["equivalent"])
    return eq.startswith("to ") or bool(IT_INFINITIVE.match(eq.split(" ")[0] if eq else ""))


NOT_A_READING = re.compile(r"\b(kanji|hanzi|hanja|grade|radical|character|jōyō|kyōiku)\b", re.I)
AFFIX_POS = ("character", "counter", "suffix", "prefix", "affix", "name")


def _a_reading(s):
    """A sound that is a reading: no description of the character (ja.db's character rows hold "First grade kyōiku
    kanji" in their sound column), no sentence of several capitalised words."""
    s = (s or "").strip()
    return bool(s) and not NOT_A_READING.search(s) and not (len(s.split()) > 2 and s[:1].isupper())


def _a_bare_participle(w):
    """A Persian past participle units give as its own lemma, with no ending (برخاسته before بود): a verb's meaning,
    the word ending in ه, no form named."""
    word = " ".join(w["unit"].get("words") or ())
    return word.endswith("ه") and not glossphrase_features(w).get("tense") and _a_verb_meaning(w) and \
        clean(w["equivalent"] or "").startswith("to ")


def glossphrase_features(w):
    import glossphrase
    return glossphrase.features(w["endings"])


def _bilingual_id(w):
    """The id of the bilingual dictionary's entry the word's unit was chosen from, or None."""
    e = w["unit"].get("entry") or {}
    return e.get("id") if e.get("dict") == "bilingual" else None


def _head_sound(code, lemma, entry=None):
    """The sound of the lemma's head: the chosen entry's, where it is a reading and no character row; else the
    look-up's head sound where it is one; else the first word entry's (a noun, a verb, a pronoun before a counter,
    an affix or a name), never a character row's where another entry of the lemma has a sound (車 kuruma)."""
    import lookup
    try:
        h = lookup.entry_of(code, lemma)
    except Exception:                   # noqa: BLE001
        h = None
    head = (h or {}).get("head_sound") or ""
    rows = []
    try:
        rows = lookup._conn(code).execute("SELECT id, pos, translit FROM entry WHERE headword = ? ORDER BY id",
                                          (lemma,)).fetchall()
    except Exception:                   # noqa: BLE001  no such table or dictionary: the look-up's sound alone
        pass
    if entry is not None:
        own = next((r for r in rows if r[0] == entry), None)
        if own and own[1] != "character" and _a_reading(own[2]):
            return own[2]
    if _a_reading(head) and (h or {}).get("pos") != "character":
        return head
    for pick in (lambda r: (r[1] or "") not in AFFIX_POS, lambda r: (r[1] or "") != "character"):
        got = next((r[2] for r in rows if pick(r) and _a_reading(r[2])), "")
        if got:
            return got
    if head and _a_reading(head):
        return head
    if " " in lemma.strip():            # a compound verb no entry heads (گردن زدن): its words' own sounds, each
        # looked up without the vowel marks a joined head may carry (a table head's مُعْتَقِد بودَن, به اسمِ)
        parts = [_head_sound(code, re.sub("[\u064b-\u065f\u0670]", "", x)) for x in lemma.split()]
        if all(parts):
            return " ".join(parts)
    return ""


# --------------------------------------------------------------------- the seam
def _bare(code, sentence):
    """The sentence with the vowelled pass's marks taken off (a book's fa may carry them: every reader reads the bare
    form) -> (bare, to_bare, to_text): to_bare[i] is the bare offset of the text's offset i, to_text[k] the text's
    offset of the bare offset k; both reach one past the end."""
    L = languages.get_or_default(code)
    keep = [i for i, ch in enumerate(sentence) if L.strip(ch)]
    if len(keep) == len(sentence):
        ident = list(range(len(sentence) + 1))
        return sentence, ident, ident
    to_bare, k = [], 0
    for i in range(len(sentence) + 1):
        to_bare.append(k)
        if k < len(keep) and keep[k] == i:
            k += 1
    return "".join(sentence[i] for i in keep), to_bare, keep + [len(sentence)]


def read_sentence(code, gloss, sentence, chunks=None, variety=None, context=None, levels=None, earlier=None):
    """One sentence glossed: -> {"words": [WordChoice], "chunks": [{"tr", "kana", "en", "voc", "evidence"}] for
    each chunk span given, "level": [...]}.  `chunks` is [[start, end], ...] (the whole sentence where None).  A
    vowelled sentence is read bare; the words' spans are given back in the sentence as it came."""
    AGREED.clear()
    text = sentence
    sentence, to_bare, to_text = _bare(code, text)
    if chunks:
        chunks = [[to_bare[s], to_bare[e]] for s, e in chunks]
    r = _read_bare(code, gloss, sentence, chunks, variety, context, levels, earlier,
                   written=(text, to_bare, to_text) if sentence != text else None)
    if sentence != text:
        for w in r["words"]:
            w["span"] = [to_text[w["span"][0]], to_text[w["span"][1]]]       # the marks after its last letter too
            w["unit"] = dict(w["unit"], pieces=[[to_text[a], to_text[b]] for a, b in w["unit"].get("pieces") or ()])
    return r


def _tspans(translation):
    import glosstranslate
    return glosstranslate.words(translation) if translation else []


def _model_links(code, gloss, sentence, us, translation, tspans):
    """{unit index: {translation word index}} by the sentence model, {} where there is none."""
    import glosstranslate
    a_spans = [[list(p) for p in (u.get("pieces") or [u["span"]])] for u in us]
    got = glosstranslate.links(code, gloss, [{"a": sentence, "b": translation, "a_spans": a_spans,
                                              "b_spans": [[list(t)] for t in tspans]}])
    out = {}
    for i, k, _score in (got[0] if got else ()):
        if 0 <= i < len(us) and 0 <= k < len(tspans) and tspans:
            out.setdefault(i, set()).add(k)
    return out


_LATIN = str.maketrans({"ا": "a", "آ": "a", "ب": "b", "پ": "p", "ت": "t", "ث": "s", "ج": "j", "چ": "č", "ح": "h",
                        "خ": "x", "د": "d", "ذ": "z", "ر": "r", "ز": "z", "ژ": "ž", "س": "s", "ش": "š", "ص": "s",
                        "ض": "z", "ط": "t", "ظ": "z", "ع": "", "غ": "g", "ف": "f", "ق": "g", "ک": "k", "ك": "k",
                        "گ": "g", "ل": "l", "م": "m", "ن": "n", "و": "v", "ه": "h", "ی": "i", "ي": "i", "ئ": "i",
                        "ء": "", "ة": "e", "ى": "a", "أ": "a", "إ": "i", "\u200c": ""})


def _name_like(said, word, strict=False):
    """Is the translation's word the name said `said` (hari ~ Harry, tom ~ Tom)?  Letters folded, vowels and doubled
    letters left out, the skeletons near.  `strict`, where the name would overrule a dictionary's word: the skeletons
    the same, or of three letters at least, the same first letter and nearer (حضور is no Harry, بیات no TV)."""
    import difflib
    import unicodedata

    def skel(x):
        x = x.casefold().replace("š", "sh").replace("č", "ch").replace("ž", "zh")   # the letters' marks kept
        x = unicodedata.normalize("NFKD", x)
        x = "".join(ch for ch in x if ch.isalpha() and not unicodedata.combining(ch))
        x = x.replace("sh", "š").replace("ch", "č").replace("kh", "x").replace("w", "v").replace("y", "i")
        x = re.sub(r"(.)\1+", r"\1", x)
        return x[:1] + re.sub(r"[aeiouāēīōū]", "", x[1:])
    if said and not re.search(r"[a-zA-Z\u00c0-\u024f]", said):
        said = said.translate(_LATIN)   # a name with no sound: its letters, roughly (فلیتویک ~ flitvik)
    a, b = skel(said), skel(word)
    if not (a and b):
        return False
    if strict:
        same = lambda x, y: x == y or (min(len(x), len(y)) >= 3 and x[0] == y[0] and
                                       difflib.SequenceMatcher(None, x, y).ratio() >= 0.75)
        return same(a, b) or same(a[:1] + a[1:].replace("v", ""), b[:1] + b[1:].replace("v", ""))   # و a vowel
    near = lambda x, y: x == y or difflib.SequenceMatcher(None, x, y).ratio() >= 0.6
    return near(a, b) or near(a[:1] + a[1:].replace("v", ""), b[:1] + b[1:].replace("v", ""))   # و a vowel


NAMES = True   # names and words nothing reads (docs/glossing.md "Names"); each part alone switchable for the A/B:
SOUND_NEVER_MEANING = True      # a word's sound never stands for its meaning in a meaning line (fa 105 «godihā»;
                                # 19 of en-fa's 59 wrong): a name keeps its sound or spelling, any other word none


def _name_said(w):
    """Is the word one a name's sound or spelling may stand for: a name by units, the parse or a sign?"""
    return w["unit"].get("kind") == "name" or w["unit"].get("sort") == "name" or \
        (w.get("evidence") or {}).get("chose") == "name" or bool(w.get("name_sign")) or bool(w.get("spelt_as"))


NAME_FROM_TRANSLATION = True    # (a) English into another script: a name takes the translation's own spelling of it,
                                # matched by sound (Warren Smith: وارن اسمیت)


def _names_from_translation(gloss, words, translation):
    """Each English word standing as itself with a capital (a name), no equivalent, takes the translation's word
    in the learner's script whose sound agrees with it -> w["spelt_as"]; a word nothing in the translation sounds
    like keeps its Latin spelling."""
    import glosssound
    toks = re.findall(r"[^\s.,!?;:«»\"“”()؟،؛—–-]+", translation)
    used = set()
    for w in words:
        text = " ".join(w["unit"].get("words") or ()) or w.get("lemma") or ""
        if w.get("equivalent") or w["unit"].get("kind") == "grammar" or not text[:1].isupper():
            continue
        out = []
        for part in text.split():
            for k, t in enumerate(toks):
                if k in used:
                    continue
                tr = (glosssound.line(gloss, t) or {}).get("tr") or ""
                if tr and _sound_agrees(tr, part):
                    out.append(t)
                    used.add(k)
                    break
            else:
                out = []
                break
        if out:
            w["spelt_as"] = " ".join(out)


EN_AS_WRITTEN = True    # (c) English into another script (fa, ar, hi, ja, zh): a word standing as itself is written
                        # in its Latin letters, never its IPA («ˈwɑrən smɪθ»)
SAME_SCRIPT_SPELLING = True    # a word standing as itself in a gloss of the source's own script: its spelling
NAME_NO_DROP = True     # 1. a unit nothing is chosen for stands in its own sound in a composed gloss, never left out
NAME_STRICT = True      # 3. a name is one by a sign; a word with meanings is the translation's name only with its
#                         consonants agreeing (مشنگ is no Ming)
VERB_FITS = False         # (7) a span contradicting the chunk's verb's endings is not taken: composed instead
PERSON_AGREES = True      # Design 1, switch 2 (tr 130 "I never left" for -k, de 118.5): VERB_FITS's refusal of a span
#                           whose subject the verb's endings deny, alone: the next span or a part gloss stands, never
#                           VERB_FITS's composed retry without the borrowed words (it lost fa 25)
SPAN_END = True          # (7) a span ends on the chunk's own words, not on the next clause's first (in, and, that)
COMPOSED_CLEAN = True    # (8) no label of ours inside a composed gloss ("(obj.)"); a compound noun keeps its plural
JOINED_TOLD = True       # (6) 119: the pieces of a join no dictionary lists are marked `joined` for the writer
POS_OVER_BARE = True     # (d) 95: a sense with no part of speech loses to one with the parse's
VOC_LINE_SOUND = True    # (d) 95: a vocabulary line with no head sound takes the chunk's line's sound of the word
NEG_SENSE = True         # rule 4 (24): a negative meaning wants a negated sentence, a negated sentence its negative one
WHOLE_MEANING = True     # rule 3 (29): a meaning of several words matches whole; the chunk's modal inside the span
WHOLE_MOSTLY = True      # ... and refuses only a span mostly made of that meaning's piece (de 23.2, 117.1, 120.0)
REPEAT_NEAR = True       # rule 2 (58): a translation word said again is claimed where the chunk's piece stands
PROPN_CASELESS = True    # (N) hi-en सामान "luggage", लहू "blood": PROPN alone names no dictionary word where no capital
NOUNS_CAPITALISED = {"de", "lb"}     # languages that capitalise every noun: a capital or PROPN alone names nothing
_AUX_EN = {"have", "has", "had", "having", "will", "would", "shall", "should", "do", "does", "did", "'ll", "'d",
           "'ve"}
COMPLETE_OWN_MEANINGS = True    # A2 adds no pronoun whose other meaning the span already says (they / she)
CLOSED_NO_PLURAL = True  # a pronoun, article or relative of English takes no plural ending (yous, whos)
CLOSED_EN = {"i", "you", "he", "she", "it", "we", "they", "he/she", "me", "him", "her", "us", "them", "who", "whom",
             "whose", "which", "that", "this", "these", "those", "what", "my", "your", "his", "its", "our", "their",
             "one", "each", "every", "some", "any", "all", "both", "none", "the", "a", "an", "such", "own", "whoever",
             "myself", "yourself", "himself", "herself", "itself", "ourselves", "themselves", "oneself"}
PARSE_CLASS = True       # a determiner or pronoun of the parse takes a sense of its class where the entry has one
CLOSED_POS = {"DET": {"det", "article", "determiner", "pron", "pronoun"}, "PRON": {"pron", "pronoun", "det"}}
PARSE_DECIDES = True     # (2) German er/ihn "it", der "who": a pronoun's or article's meaning by the parse's features
GRAMMAR_TO_WRITER = False  # (129's arm) an unconfirmed grammar word: nothing said, the writer offered its senses
GRAMMAR_FALLBACK = True  # rule 1 (89, 129, 87): a grammar word of glossphrase's closed list with senses is chosen like
#                          any word where a witness chooses (دیگر "no longer", بعد "then"); the list's word otherwise
AUX_NOTE = True             # units' auxiliary with a `note` (Hindi's closed set): the note is its meaning
AUX_NOTE_SAID = {"can", "could", "already", "must", "may", "might", "should", "will", "would"}
EN_AGREE_SEAM = True        # English as the text: glossphrase.agree after the verb groups (entext's agreement.md)
USES_VOTE = True        # en-fa 57 «It took» طول کشیدن: the translation's «طول کشيد» (Arabic yeh, a past stem) said
                        # by lemma (glossuses.uses, entext) counts as the translation's witness; a whole compound
                        # outweighs a one-word match by its pieces
LIST_YIELDS = True      # en-fr 0, 75, 95, 81: a sense the translation or the links confirm stays a meaning even
                        # where it equals the closed list's word (a bare marker gives the span's guards nothing)
PERIPHRASTIC_FINAL = True   # English auxiliaries of several words (glossphrase.periphrastic): the table word is
#                             final, never the vote's, never read word by word (en-tr 9, 138 kalkış; en-de 143)
NAME_PHRASE_PART = True  # a frequency name the translations write second in a capitalised phrase (Privet Drive) names nothing alone
NAME_BY_SOUND = True    # the list's spelling: nearest the name's sound first, then the commonest (هوچ huč: Hooch 4, not Hutch 11)
NAME_FREQUENT = True    # part 2: a dictionary word the book's translations spell as one name, 3+ times, 2 in 3
FREQUENT_MIN, FREQUENT_SHARE = 3, 2 / 3
NAME_BOOK = True        # 5. a book's own names (book_names): a word it repeats and no dictionary has is a name, and
#                         each name is spelt everywhere in the book as its translations spell it most often


def _name_sign(code, gloss, u, upos, ctx, surface):
    """Why a unit units or the analyzer call a name is one, or None where nothing says so: "analyzer" (PROPN),
    "units" (units sure of it by the dictionary's name entry, a title before it, the parse or a name beside it), "translation" (a
    capitalised word of the translation, not first in it only, whose consonants agree with its sound)."""
    caps_nouns = languages.get_or_default(code).code.split(".")[0] in NOUNS_CAPITALISED or (
        PROPN_CASELESS and not any(ch.isupper() or ch.islower() for ch in surface))
    # (N) a script with no capitals (hi, fa, ar, ja, zh): PROPN is the tagger's guess with no letter case behind it
    if upos == "PROPN" and not (NAME_STRICT and caps_nouns and _ordinary_meanings(code, gloss, u.get("lemma")
                                                                                  or surface)
                                and not _beside_a_name(code, gloss, u, ctx)):
        return "analyzer"     # (4) German capitalises every noun: PROPN alone is no name the dictionary has (Schach)
    if u.get("sure") and (u.get("sort") == "name" or u.get("kind") == "name") and \
            u.get("name_by", "entry") in ("entry", "title", "beside", "propn") and not (
            caps_nouns and u.get("name_by") == "propn" and _ordinary_meanings(code, gloss, u.get("lemma") or surface)):
        return "units"        # a name heard from the translation (name_by "names") must agree by its sound, below
    if NAME_FREQUENT and lookup_fold(surface, languages.get_or_default(code)) in ctx.get("frequent", ()):
        return "book"         # part 2: the book's translations spell this word of the dictionary as one name (Ron)
    if NAME_STRICT and _ordinary_meanings(code, gloss, u.get("lemma") or surface):
        return None
    if NAME_BOOK and ctx.get("region") and lookup_fold(surface, languages.get_or_default(code)) in ctx["region"]:
        return "book"         # a word the book repeats and no dictionary has (gloss_units' _repeated_names)           # شیر "lion": a word of ordinary meanings is no name by a capital of the translation alone
    t = ctx.get("translation") or ""
    said = _head_sound(code, u.get("lemma") or surface) or surface.translate(_LATIN)
    if any(_sound_agrees(said, c) for c in _latin_names(gloss, t, code, ctx.get("sentence") or "")):
        return "translation"
    return None


def _beside_a_name(code, gloss, u, ctx):
    """(4) A PROPN next to a PROPN no dictionary has (Mendel Singer: Singer beside Mendel) -> True."""
    sentence, analysis = ctx.get("sentence") or "", ctx.get("analysis")
    a, b = u["span"][:2]
    for v in ctx.get("units") or ():
        c, d = v["span"][:2]
        if v is u or not (0 <= a - d <= 1 or 0 <= c - b <= 1) or sentence[min(b, d):max(a, c)].strip():
            continue
        if _upos_at(analysis, v["span"]) == "PROPN" and not _ordinary_meanings(
                code, gloss, v.get("lemma") or sentence[c:d]):
            return True
    return False


def _book_spelling(code, w, book):
    """The book's spelling of a name-like word (a name, or a word the translation spells as one), or None."""
    if not (w["evidence"]["chose"] == "name" or w["unit"]["kind"] == "name" or w.get("named")):
        return None
    L = languages.get_or_default(code)
    word = lookup_fold(" ".join(w["unit"].get("words") or ()) or w["lemma"], L)
    return next((v for k, v in book.items() if lookup_fold(k, L) == word), None)


def book_names(code, gloss, units, variety=None, translation=None, region=None):
    """A book's own names (the owner, 2026-12-24: "a book should keep a own list of names and reuse it across that
    book"): {a name as the book writes it: the spelling its sentences' translations give it most often}.  The names
    are the words the book repeats and no dictionary has (_repeated_names); a translation gives a spelling where
    exactly one of its capitalised words agrees with the name's sound.  `units` as gloss_units takes them;
    `translation` {sentence: text}, else the translator's (cached).  Kept with the book by its caller, never in the
    lexicon, never across books."""
    L = languages.get_or_default(code)
    region = _repeated_names(code, variety, units) if region is None else region
    count, first, sounds, texts = {}, {}, {}, []
    for u in units:
        sentence = _bare(code, u["sentence"])[0]
        t = (translation or {}).get(u["sentence"]) or (translation or {}).get(sentence)
        if t is None and translation is None:
            try:
                import glosstranslate
                t = glosstranslate.translate(code, gloss, [sentence])[0]
            except Exception:           # noqa: BLE001  no translator: the book's names have no spelling yet
                t = ""
        texts.append((sentence, t or ""))
        caps = [c for c in re.findall(r"[^\W\d_]+", t or "") if c[:1].isupper()]
        have = {lookup_fold(x, L) for x in re.findall(r"[^\s.,!?:;،؟؛«»()]+", sentence)}
        for n in region:
            if lookup_fold(n, L) not in have:
                continue
            if n not in sounds:         # the name's own sound, as the sound line says it alone (hāgrid)
                import glosssound
                try:
                    sounds[n] = _head_sound(code, n) or (glosssound.line(code, n, variety=variety) or {}).get("tr") or n
                except Exception:       # noqa: BLE001  no sound: its letters
                    sounds[n] = n
            said = sounds[n]
            hits = sorted({c for c in caps if _sound_agrees(said, c)})
            if len(hits) == 1:
                c = count.setdefault(n, collections.Counter())
                c[hits[0]] += 1
                first.setdefault((n, hits[0]), len(first))
    out = {n: _spelling(sounds[n], c, lambda x, n=n: first[(n, x)]) for n, c in count.items()}
    if NAME_FREQUENT:
        out.update(_frequent_names(code, units, texts, set(out) | set(region), L))
    return out


TITLE_WORDS = {"mr", "mrs", "ms", "miss", "dr", "sir", "lady", "lord", "madam", "professor", "uncle", "aunt"}


def _second_of_phrase(before):
    """Does a translation word stand second in a capitalised phrase, right after another capitalised word that is no
    title and does not begin a sentence (Privet Drive, King's Cross; not Mr. Potter, not Lee Jordan's Lee)?"""
    m = re.search(r"(^|[.!?…:;\"“”]\s*|\s)([A-Z][^\W\d_]*(?:['’]s)?)\s+$", before)
    if not m or m.group(1).strip() or not m.start(2):
        return False                    # none before it, or the capital before it begins a sentence
    return re.sub(r"['’]s$", "", m.group(2)).casefold() not in TITLE_WORDS


def _spelling(said, count, first):
    """The spelling a book's list keeps for a name: under NAME_BY_SOUND, among the commonest and the spellings given
    twice or more, the one whose consonants sit nearest the name's sound (huč: Hooch, not the translator's commonest
    Hutch); a tie, the commonest; then the first given."""
    top = max(count, key=lambda x: (count[x], -first(x)))
    if not NAME_BY_SOUND:
        return top
    a = _consonants(said or "")
    return min((x for x in count if count[x] >= 2 or x == top),
               key=lambda x: (_edits(a, _consonants(x)), -count[x], first(x)))


def _edits(a, b):
    """The edit distance of two strings."""
    d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        p, d[0] = d[0], i
        for j, y in enumerate(b, 1):
            p, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, p + (x != y))
    return d[-1]


def _capital_by_meaning(code, written, spelt):
    """English capitalises a nationality, a language, a title, a kin word: a capital that is, case folded, one of
    the word's own ordinary meanings (عربی Arabic, شیخ Sheikh, ماما Mama, پروفسور Professor) names nothing -> True.
    A name sense of the word's own (بیل: Bill) is no ordinary meaning."""
    import glosslexicon
    try:
        ss = glosslexicon.senses(code, "en", written)
    except Exception:                   # noqa: BLE001
        return False
    mean = {clean(e["text"]).casefold() for s in ss if s.get("pos") != "name" for e in s.get("equivalents") or ()}
    return spelt.casefold() in mean


def _frequent_names(code, units, texts, known, L):
    """Part 2 (the owner's names, by their frequency in the book): a word of the dictionary that the book's
    translations spell as one name -> {as written: spelling}.  A word is a name OF THIS BOOK where, in at least
    FREQUENT_MIN of its sentences and FREQUENT_SHARE of those with a translation, exactly one capitalised word of
    the translation agrees with its sound, the same one; and that word stands capitalised away from a sentence's
    start at least once (Then, Rain at a sentence's head are no names).  ران: Ron in harry-potter-1 only."""
    import glossunits
    try:
        grammar = {lookup_fold(g, L) for g in glossunits.grammar_words(code)}
    except Exception:                   # noqa: BLE001
        grammar = set()
    known = {lookup_fold(k, L) for k in known}
    uses, written = collections.defaultdict(list), {}
    for sentence, t in texts:
        if not t:
            continue
        for x in re.findall(r"[^\s.,!?:;،؟؛«»()\"“”]+", sentence):
            k = lookup_fold(x, L)
            if len(k) < 2 or k in grammar or k in known or re.search(r"[\d\W_]", k):
                continue
            if not uses[k] or uses[k][-1] is not t:
                uses[k].append(t)
                written.setdefault(k, x)
    out = {}
    for k, ts in uses.items():
        if len(ts) < FREQUENT_MIN:
            continue
        said = _head_sound(code, written[k])
        if not said:                    # رون: a form with no head of its own, its sound as the sound line says it
            try:
                import glosssound
                said = (glosssound.line(code, written[k]) or {}).get("tr") or ""
            except Exception:           # noqa: BLE001
                said = ""
        if not said:
            continue
        hit, inner, second = collections.Counter(), collections.Counter(), collections.Counter()
        for t in ts:
            caps = [(m.group(0), m.start()) for m in re.finditer(r"[^\W\d_]+", t) if m.group(0)[:1].isupper()]
            agree = {c for c, _ in caps if _sound_agrees(said, c)}
            if len(agree) != 1:
                continue
            c = agree.pop()
            hit[c] += 1
            if any(c2 == c and not re.search(r"(^|[.!?…:]['\"“”’]?)\s*['\"“‘]?$", t[:at]) for c2, at in caps):
                inner[c] += 1
            if any(c2 == c and _second_of_phrase(t[:at]) for c2, at in caps):
                second[c] += 1
        if not hit:
            continue
        c, n = hit.most_common(1)[0]
        if n >= FREQUENT_MIN and n >= FREQUENT_SHARE * len(ts) and inner[c] and \
                not _capital_by_meaning(code, written[k], c) and \
                not (NAME_PHRASE_PART and second[c] >= FREQUENT_SHARE * n):
            out[written[k]] = c
    return out


NEG_EQ = re.compile(r"(?i)\b(not|no|never|none|nothing|nobody|nowhere|neither|nor|without)\b|n't\b")
NPI_EQ = re.compile(r"(?i)\b(any ?more|any longer|at all|ever|yet)\b")


def _negated(code, gloss, variety, ctx):
    """Is the sentence negated: True, False, or None where nothing says.  A unit's endings name a negative (نمی‌کرد,
    نـ; ne … pas; -mA), the parse's Polarity=Neg, or the translation holds a negation; False where a translation or
    the endings were there to say it and none did."""
    if "negated" not in ctx:
        import glossendings
        said = []
        t, a = ctx.get("translation"), ctx.get("analysis")
        if t:
            said.append(bool(NEGATION.search(t)))
        for u in ctx.get("units") or ():
            try:
                es = glossendings.endings(code, gloss, u, analysis=a, sentence=ctx["sentence"], variety=variety) or []
            except Exception:           # noqa: BLE001  a unit the endings cannot read says nothing
                continue
            if any(e.get("key") == "negative" for e in es):
                said.append(True)
                break
        else:
            if ctx.get("units"):
                said.append(False)
        if a is not None and getattr(a, "tokens", None):
            said.append(any((x.feats or {}).get("Polarity") == "Neg" for tok in a.tokens for x in tok.words))
        ctx["negated"] = any(said) if said else None
    return ctx["negated"]


def _negation_fits(best, cands, negated):
    """Rule 4 (24 «اصلا به‌کلی» "not at all completely" in "I had completely forgotten"): an equivalent is negative
    by its English (not, no, never, nothing, n't …).  In a sentence nothing negates, a negative meaning gives way to
    the same meaning listed without its negation ("not at all": "at all"); in a negated one, a meaning the
    translation or the links did not choose gives way to the word's negative-polarity meaning (دیگر … نمی‌کردند:
    "any longer"), else to its negative one."""
    if any(x[0] in ("translation", "links") for x in best["witnesses"]):
        return best
    text = clean(best["eq"]["text"]).casefold()
    if not (NEG_EQ.search(text) or any(NEG_EQ.search(c["eq"]["text"]) or NPI_EQ.search(c["eq"]["text"])
                                       for c in cands)):
        return best                     # no meaning of the word is negative: nothing to ask
    negated = negated()
    if negated is None:
        return best
    if negated is False and NEG_EQ.search(text):
        bare = re.sub(r"\s+", " ", NEG_EQ.sub("", text)).strip()
        return next((c for c in cands if clean(c["eq"]["text"]).casefold() == bare), best)
    if negated is True and not NEG_EQ.search(text) and not NPI_EQ.search(text):
        npi = [c for c in cands if NPI_EQ.search(clean(c["eq"]["text"])) and not NEG_EQ.search(clean(c["eq"]["text"]))]
        neg = [c for c in cands if NEG_EQ.search(clean(c["eq"]["text"]))]
        return (npi or neg or [best])[0]
    return best


def _ordinary_meanings(code, gloss, lemma):
    """Does the word hold an English meaning of a part of speech other than a name (شیر: lion; هری: only Harry)?"""
    import glosslexicon
    return any(s.get("pos") != "name" and s.get("equivalents") for s in glosslexicon.senses(code, gloss, lemma))


def _consonants(x):
    """A spelling's consonants by class, doubled ones once, vowels out (Hagrid, hāgrid: hgrd; McGonagall: mkgngl)."""
    import unicodedata
    x = x.casefold().replace("š", "sh").replace("č", "ch").replace("ž", "zh")
    x = unicodedata.normalize("NFKD", x)
    x = "".join(ch for ch in x if ch.isalpha() and not unicodedata.combining(ch))
    x = x.replace("sh", "s").replace("ch", "c").replace("kh", "h").replace("ph", "f").replace("gh", "g")
    x = x.translate(str.maketrans("cqzwx", "kksvh"))
    x = re.sub(r"(.)\1+", r"\1", x)                 # a doubled letter once (Haggard), before the vowels go (dād: dd)
    return re.sub(r"[aeiouyāēīōū']", "", x)


def _sound_agrees(said, word):
    """Do the consonants of a name's sound agree with a translation word's (hāgrid ~ Hagrid, flitvik ~ Fleetwick):
    the same first, and every consonant of the sound, in order, in the word (mašang is no Ming, dādli no Daly)."""
    a, b = _consonants(said or ""), _consonants(word or "")
    if not (a and b) or a[0] != b[0]:
        return False
    it = iter(b)
    return all(ch in it for ch in a)


def _claims(gloss, w, tw, tcase):
    """The translation's words a chosen word stands for: its chosen equivalent where the links or the translation
    show it, else an alternative the links show; a name, the capitalised word that sounds like it."""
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


IDIOM_KINDS = ("idiom", "compound-verb", "split-verb", "phrase", "proverb")


BORROW = True           # (b) a word the translation says, in the translation's words
BORROW_ORDER = True     # the borrowed words in the translation's order
JOIN_PARTS = True       # (a) neighbouring borrowed words joined into one part of the translation


def _compose_parts(code, gloss, mine, words, order, said, translation, tspans, tw, claimed_all):
    """The chunk's phrase in parts: each word as said, a word the translation says in the translation's words (b),
    neighbouring ones joined (a), nothing said twice -> (parts, changed): changed, a borrowed part changed words."""
    parts, lent = [], []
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


NEGATION = re.compile(r"(?i)\b(not|no|never|cannot|non|mai|nessun[oa]?)\b|n't\b")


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
    for k in range(lo, hi + 1):         # a word glossagree made the chunk's claim says how
        if (translation, k) in AGREED and claimed.get(k, set()) & mine_set and k not in confirmed:
            confirmed[k] = AGREED[(translation, k)]
    CONFIRMED.update({tw[k]: v for k, v in confirmed.items()})
    return text


DIVIDE = True           # L1: the whole translation divided among the chunks at once (docs/glossing.md), in window mode:
                        # on by the coordinator's ruling after turn 11's measures
REFUSED_PIECES = []     # the pieces the division gave and the span's rule refused: read by the drives, never by a page
CONFIRM = True          # 6.M.3: a content word no listed equivalent says is the chunk's on two confirmations of
                        # different kinds (`_kinds`; elimination is none); on by the ruling after its measure.  `same` (a listed equivalent) alone, as before
CONFIRMED = {}          # the last accepted piece's confirmed words: {word: [kinds]}
POOL = True             # 6.M.1 (on by the ruling, POOL_SHORT 0): more translations to take a piece from (the beam's next answers, clause by clause)
POOL_BEAM = 3           # the beam's answers asked for, where the translator's door gives them
POOL_SHORT = 0          # a clause of this many words or fewer is translated with its neighbour (0: every clause
                        # alone); measured both ways
# 6.M.2: aligners as plug-ins.  Each: f(code, gloss, sentence, chunks, translation, tspans) -> None (cannot here) or
# {"strength": [[s for each chunk] for each translation word], "unexpressed": [chunk indexes]}, s in 0..1, the
# translation's words as glosstranslate.words gives them (tspans).  The lexicon's equivalents and the links are the
# built-in one (`_sentence_claims`); the others plug in by name, each behind its switch.
ALIGNERS = {"attribute": False, "copier": False}
ALIGN_STRONG = 0.5
ATTRIBUTE_SECONDS = []    # the seconds each glossscore.attribute question took (measured beside the page's)
ALIGNER_SECONDS = []      # the seconds each glossmodel.divide question took (measured beside the page's)      # a plug-in's strength from which a word counts as the chunk's
DIVIDE_MODE = "window"  # "window": the division settles whose claims are whose, each chunk's span then found as
                        # before (its leads, edge words, the grammar word's pull); "piece": the division's piece itself
DIVIDE_MAX = 10         # chunks in one sentence the search takes; more and the chunk-by-chunk span stands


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


AGREED = {}             # {(translation, word index): [glossagree's kinds]}: the claims glossagree made, for the evidence


def _agreed_claims(gloss, words, claimed, translation, tw):
    """A translation word no equivalent claims that agrees with a unit's listed equivalents by pages' glossagree, by
    `same` or by two kinds of its own, is that unit's claim (6.M.3: "volume" for kitap's "book")."""
    try:
        import glossagree
    except Exception:                   # noqa: BLE001  not installed: nothing
        return
    stop = _stop(gloss)
    units = [(i, [c for c in [w.get("equivalent")] + [a.get("equivalent") for a in w.get("alts") or ()] if c],
              w["unit"].get("pos") or None) for i, w in enumerate(words)
             if w["unit"]["kind"] != "grammar" and w.get("marker") is None and w.get("equivalent")]
    for k, t in enumerate(tw):
        if k in claimed or t in stop or not re.search(r"[^\W\d_]", t):
            continue
        for i, eqs, pos in units:
            try:
                kinds = sorted({x.get("kind") for x in glossagree.agree(gloss, t, eqs, pos) or () if x.get("kind")})
            except Exception:           # noqa: BLE001
                kinds = []
            if "same" in kinds or len(kinds) >= 2:
                claimed.setdefault(k, set()).add(i)
                AGREED[(translation, k)] = kinds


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


def _copier_strength(got, translation, tspans, n):
    """glossmodel.divide's answer {"pieces", "left", "words", "chunk_of"} as an aligner's strengths: a translation word
    of ours that overlaps one of its words in chunk j's piece -> 1.0 for j.  An empty piece, and a word left over, are
    no evidence either way (an empty line is most often one line voiding another), so neither is "unexpressed"."""
    if not got or len(got.get("pieces") or ()) != n:
        return None
    theirs = got.get("words") or []
    chunk_of = {int(k): v for k, v in (got.get("chunk_of") or {}).items()}
    strength = []
    for a, b in tspans:
        row = [0.0] * n
        for i, (x, y) in enumerate(theirs):
            if x < b and a < y and i in chunk_of and 0 <= chunk_of[i] < n:
                row[chunk_of[i]] = 1.0
        strength.append(row)
    return {"strength": strength, "unexpressed": []}


def _copier_earned(code, gloss):
    """Whether the writing model earned dividing for this language: the models lane's earning (earned_jobs "divide"),
    never a list kept here.  ALIGNERS["copier"] == "always" asks it everywhere (to measure)."""
    if ALIGNERS.get("copier") == "always":
        return True
    try:
        import glossmodel
        return "divide" in glossmodel.earned_jobs(code, gloss)
    except Exception:                   # noqa: BLE001
        return False


def _plugin_aligners(code, gloss, sentence, spans, translation, tspans, meanings=None):
    """{name: {"strength": ..., "unexpressed": ...}} from the aligners switched on and installed: sound's
    glossscore.attribute(code, gloss, sentence, chunks, translation, tspans) in that shape, models'
    glossmodel.divide(code, gloss, sentence, translation, chunk texts, meanings) read through _copier_strength.  An
    aligner that fails, answers None or is not earned is one witness fewer."""
    out = {}
    for name, on in ALIGNERS.items():
        if not on:
            continue
        got = None
        try:
            if name == "attribute":
                import glossscore
                f = getattr(glossscore, "attribute", None)
                t0 = time.time()
                got = f(code, gloss, sentence, [list(x) for x in spans], translation,
                        [list(t) for t in tspans]) if f else None
                ATTRIBUTE_SECONDS.append(time.time() - t0)
            elif name == "copier" and _copier_earned(code, gloss):
                import glossmodel
                t0 = time.time()
                raw = glossmodel.divide(code, gloss, sentence, translation,
                                        [sentence[a:b] for a, b in spans], meanings)
                ALIGNER_SECONDS.append(time.time() - t0)
                got = _copier_strength(raw, translation, tspans, len(spans))
        except Exception:               # noqa: BLE001  an aligner that fails stands aside
            got = None
        if got and len(got.get("strength") or ()) == len(tspans):
            out[name] = got
    return out


def _kinds(gloss, j, k, mine, words, tw, aligned, others, alone, agree_with):
    """The kinds of confirmation that translation word k is chunk j's, besides a listed equivalent: `links` (the
    sentence model links a unit of the chunk to it), `alone` (the chunk translated alone says it), `second` (another
    translation of the pool says it in the chunk's piece), each plug-in aligner by its name, and the agreement kinds
    by meaning (`glossagree`: defined, synonym, shared, near)."""
    got = set()
    if any(k in (words[i]["unit"].get("_links") or ()) for i in mine):
        got.add("links")
    a = alone()
    if a and any(_same(gloss, tw[k], x) or _same(gloss, x, tw[k]) for x in a):
        got.add("alone")
    if any(any(_same(gloss, tw[k], x) or _same(gloss, x, tw[k]) for x in piece) for piece in others):
        got.add("second")
    for name, al in aligned.items():
        if j in (al.get("unexpressed") or ()):
            continue
        row = al["strength"][k]
        if j < len(row) and row[j] >= ALIGN_STRONG and row[j] == max(row):
            got.add(name)
    if agree_with is not None:
        got |= set(agree_with(tw[k]))   # glossagree's: `same` alone is enough (the span's rule reads it so)
    return got


def _agree_for(gloss, words, mine):
    """f(word) -> the glossagree kinds by which word agrees with a listed equivalent of one of the chunk's units, or
    None where glossagree is not installed."""
    try:
        import glossagree
    except Exception:                   # noqa: BLE001
        return None
    eqs = [(c, words[i]["unit"].get("pos") or "") for i in mine for c in
           [words[i]["equivalent"]] + [a["equivalent"] for a in words[i].get("alts") or ()] if c]

    def f(word):
        kinds = set()
        for eq, pos in eqs:
            try:
                kinds |= {x if isinstance(x, str) else x.get("kind") for x in
                          glossagree.agree(gloss, word, [eq], pos) or ()}
            except Exception:           # noqa: BLE001
                return set()
        return {x for x in kinds if x}
    return f


def _segmented_member(code, gloss, sentence, translation, chunks):
    """sound's glossscore.segmented: the sentence asked of quickmt with the chunks' boundaries marked by a slash (its
    sign; the only one measured to come back), its pieces joined as one member; nothing where the sign did not come
    back or quickmt is not installed for the pair."""
    import glossscore
    got = glossscore.segmented(code, gloss, sentence, [list(c) for c in chunks or ()], provider="quickmt",
                               sign="slash")
    return [{"text": " ".join(p.strip() for p in got if p and p.strip()), "by": "quickmt", "how": "segmented"}] \
        if got and len(got) == len(chunks or ()) else []


POOL_MAKERS = [_segmented_member]   # f(code, gloss, sentence, translation, chunks) -> [member]: other lanes'
                        # reshaped translations, each member {"text", "by", "how"}, kept only if glossscore.keeps
                        # says ok (near >= 0.96); grown, windowed, literal are NOT among them (measured worse)
POOL_SEGMENTED = False  # step 5: sound's segmented as a member; off until measured


def _pool(code, gloss, sentence, translation, use, chunks=None):
    """The pool's further translations of the sentence: the translator's next answers of the beam, where its door
    gives them, and the sentence translated clause by clause (glossunits.clauses), where units gives the clauses,
    and what `POOL_MAKERS` hand in -> [{"text", "by" (the provider id, or the maker's lane), "how" ("beam",
    "clauses", "segmented", "swap", "literal", "mixed")}]; the whole-sentence first answer is not among them (it stays
    the witness and the default).  A reshaped member is kept only where glossscore.keeps says the meaning stayed."""
    import glosstranslate
    out = []
    if not POOL or "translator" not in use:
        return out
    nbest = getattr(glosstranslate, "translate_n", None)
    if nbest:
        try:
            for t in (nbest(code, gloss, [sentence], POOL_BEAM) or [[]])[0][1:]:
                if t and t.strip() and t.strip() != translation.strip():
                    out.append({"text": t, "by": glosstranslate.translator(code, gloss), "how": "beam"})
        except Exception:               # noqa: BLE001
            pass
    try:
        import glossunits
        clauses = getattr(glossunits, "clauses", None)
        cuts = sorted({x for c in chunks or () for x in c})
        cl = clauses(code, sentence, cuts or None, analysis="auto" if "analyzer" in use else False) \
            if clauses else None
    except Exception:                   # noqa: BLE001
        cl = None
    if cl and POOL_SHORT:              # «مادرم گفت», «yemek yedim,»: a short clause joined to the next (the last
        joined_cl = []                  # to the one before)
        for a, b in cl:
            if joined_cl and len(sentence[joined_cl[-1][0]:joined_cl[-1][1]].split()) <= POOL_SHORT:
                joined_cl[-1] = (joined_cl[-1][0], b)
            else:
                joined_cl.append((a, b))
        if len(joined_cl) > 1 and len(sentence[joined_cl[-1][0]:joined_cl[-1][1]].split()) <= POOL_SHORT:
            joined_cl[-2:] = [(joined_cl[-2][0], joined_cl[-1][1])]
        cl = joined_cl
    if cl and len(cl) > 1:
        texts = [sentence[a:b].strip() for a, b in cl]
        got = glosstranslate.translate(code, gloss, texts)
        joined = " ".join(x.strip() for x in got if x and x.strip())
        if joined and joined.strip() != translation.strip():
            out.append({"text": joined, "by": glosstranslate.translator(code, gloss), "how": "clauses"})
    for maker in POOL_MAKERS:
        if maker is _segmented_member and not POOL_SEGMENTED:
            continue
        try:
            got = maker(code, gloss, sentence, translation, chunks) or []
        except Exception:               # noqa: BLE001  a maker that fails stands aside
            got = []
        for m in got:
            if not (m.get("text") or "").strip() or m["text"].strip() == translation.strip():
                continue
            try:
                import glossscore
                keeps = getattr(glossscore, "keeps", None)
                kept = keeps(code, gloss, sentence, translation, m["text"]) if keeps else None
                if not (kept or {}).get("ok"):
                    continue            # no meaning check (no sentence model: ok None), or the meaning changed
            except Exception:           # noqa: BLE001
                continue
            out.append({"text": m["text"], "by": m.get("by") or "", "how": m.get("how") or ""})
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


def _on_written(analysis, to_text, text):
    """The analysis of the bare sentence, its tokens moved onto the sentence as written."""
    import dataclasses
    if analysis is None:
        return None
    toks = tuple(dataclasses.replace(t, start=to_text[t.start], end=to_text[t.end], sentence=text)
                 for t in analysis.tokens)
    return dataclasses.replace(analysis, text=text, tokens=toks)


def _to_bare_spans(x, to_bare):
    """A unit's, group's or sound piece's spans moved from the written sentence onto the bare one."""
    x = dict(x)
    if x.get("span"):
        x["span"] = [to_bare[x["span"][0]], to_bare[x["span"][1]]]
    if x.get("pieces") and isinstance(x["pieces"][0], (list, tuple)):
        x["pieces"] = [[to_bare[a], to_bare[b]] for a, b in x["pieces"]]
    return x


def _spelt_as_name(surface, u, cands, translation, code=None):
    """A one-word unit the translation spells as a name (سامي: "Sami", whose dictionary says "Semitic"): its letters
    like exactly one capitalised word of the translation, that word none of its meanings, and no meaning of it
    witnessed by the translation or the links. Two witnesses: the spelling and the silence of every meaning."""
    if not translation or len((u.get("words") or [surface])) != 1 or u.get("kind") not in ("word", None):
        return False
    caps = sorted({w for w in re.findall(r"[^\W\d_]+", translation) if w[:1].isupper()})
    hits = [c for c in caps if _name_like(surface, c, strict=True)]
    if NAMES and NAME_STRICT and code:      # a word with an ordinary entry: never a name by the translation's capital
        return False                        # alone (40 مشنگ "Ming"); the name entry or the analyzer say so
    if len(hits) != 1:
        return False
    if any(x[0] in ("translation", "links") and x[1] > 0 for c in cands for x in c["witnesses"]):
        return False
    hit = hits[0].casefold()
    return not any(hit in clean(c["eq"]["text"]).casefold().split() for c in cands)


def _names_spelt(text, us, translation, to_text=None):
    """{a name as the text writes it: the translation's spelling} for the sound line (هری: Harry): a name unit, or a
    word no dictionary has, whose letters are like exactly one capitalised word of the translation."""
    if not translation:
        return {}
    caps = sorted({w for w in re.findall(r"[^\W\d_]+", translation) if w[:1].isupper()})
    out = {}
    for u in us:
        if not (u.get("kind") == "name" or (u.get("kind") == "word" and u.get("entry") is None
                                             and u.get("sure") is False)):
            continue
        s, e = u["span"]
        if to_text is not None:
            s, e = to_text[s], to_text[e]
        word = text[s:e].strip()
        parts = {}
        for part in word.split() if " " in word else ():     # a name of several words (هرمیون گرنجر): each
            hits = [c for c in caps if _name_like(part, c)]  # spelt as the translation spells it
            if len(hits) == 1:
                parts[part] = hits[0]
        if parts:
            out.update(parts)
            continue
        hits = [c for c in caps if _name_like(word, c)]
        if word and len(hits) == 1:
            out[word] = hits[0]
    return out


def _bounds_on(bounds, to_text):
    """The chunks' spans on the bare sentence moved onto the sentence as written."""
    return None if bounds is None else [(to_text[s], to_text[e]) for s, e in bounds]


NESS_NOT = ("ing", "ed", "ent", "ant", "ous", "al", "ic", "ive", "ful", "less", "able", "ible", "ish", "ness")


def _ness(gloss, core):
    """An adjective made a noun by its ending (Persian ی, key ness): English adds -ness where it takes it (smallness,
    happiness), else says "being …" (being frightening); Italian "l'essere …", the adjective as its entry heads it."""
    core = core.strip()
    if gloss == "it":
        return "l'essere " + " ".join(_it_adjective(x) for x in core.split())
    if " " in core or core.endswith(NESS_NOT):
        return "being " + core
    return (core[:-1] + "i" if core.endswith("y") and len(core) > 2 and core[-2] not in "aeiou" else core) + "ness"


_IT_ADJ = {}


def _it_adjective(word):
    """An Italian adjective as its entry heads it (piccola, gialle: piccolo, giallo), by the dictionary's form table
    where the form names one adjective only; else the word as it is."""
    if word not in _IT_ADJ:
        out = word
        try:
            import lookup
            heads = {r[0] for r in lookup._conn("it").execute(
                "SELECT e.headword FROM form f JOIN entry e ON e.id = f.entry_id WHERE f.form = ? AND e.pos = 'adj'",
                (word,))}
            if len(heads) == 1:
                out = heads.pop()
        except Exception:               # noqa: BLE001  no Italian dictionary: the word as given
            pass
        _IT_ADJ[word] = out
    return _IT_ADJ[word]


def _grammar_name(code, gloss, u, endings):
    """A grammar word's name where units gives it one (an ending keyed `grammar`: 的 "of, 's", 了 "done", は "(topic)"),
    in the learner's language from the look-up's own table (lib/lang/<code>.lookup.json `grammar`), else as units
    names it; said in the phrase by its first name ("of"), its parenthesised names as they are."""
    if u.get("kind") != "grammar":
        return None
    name = next((e.get("name") for e in endings or () if e.get("key") == "grammar" and e.get("name")), None)
    if not name:
        return None
    if gloss != "en":
        import lookup
        row = (lookup.rules(code).get("grammar") or {}).get((u.get("words") or [u.get("lemma")])[0]) or {}
        name = row.get(gloss) if isinstance(row, dict) and row.get(gloss) else None
        if not name:
            return None
    return name if name.startswith("(") else re.split(r",\s*", name)[0]


NOT_A_NAME_POS = ("adj", "adv", "pron", "det", "prep", "conj", "intj", "particle", "num", "article", "postp")


def _latin_names(gloss, translation, code=None, sentence=""):
    """The translation's names in Latin letters, for units to hear in the sentence: its capitalised words, none of
    them a small word of the learner's language (The, When, I) nor a word it writes in small letters elsewhere; a
    sentence's first word only when its small form is no adjective, adverb or small word in dict/en.db ("Poor guy…",
    "All right!" none; Tom one); for a source in Latin letters only the names the sentence writes itself (Hasan'ın)."""
    if not translation:
        return set()
    small = _stop(gloss) | PREPOSITIONS.get(gloss, set()) | SMALL_WORDS.get(gloss, set()) | {"i"}
    toks = [(m.group(0), m.start()) for m in re.finditer(r"[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ'’\-]*", translation)]
    lower = {t for t, _ in toks if t[:1].islower()}
    first = {at for t, at in toks if not translation[:at].strip() or re.search(r"[.!?…]['\"’”»)]*\s*$|^[\s\"'“«—–-]*$",
                                                                          translation[:at])}
    out = set()
    for t, at in toks:
        if not t[:1].isupper() or t.isupper() or t.casefold() in small or t.casefold() in lower:
            continue
        t = re.sub(r"['’]s$", "", t)
        if at in first and _common_word(t.casefold()):
            continue
        out.add(t)
    if sentence and len(re.findall(r"[A-Za-zÀ-ÿ]", sentence)) > len(sentence) / 3:    # a source in Latin letters
        out = {t for t in out if re.search(r"(?<![^\W\d_])" + re.escape(t) + r"(?![a-zà-ÿ])", sentence)}
    return out


def _common_word(word):
    """dict/en.db holds `word` in small letters as an adjective, an adverb or a small word."""
    import lookup
    c = lookup._conn("en")
    if c is None:
        return False
    try:
        return c.execute("SELECT 1 FROM entry WHERE headword = ? AND pos IN (%s) LIMIT 1" % ",".join(
            "?" * len(NOT_A_NAME_POS)), (word,) + NOT_A_NAME_POS).fetchone() is not None
    except Exception:
        return False


def _units_as_written(code, sentence, analysis, variety, written, names, register=None, bounds=None):
    """units, groups and the sound line read the sentence AS WRITTEN (a reading edition's kasra is the ezafe), their
    spans given back on the bare sentence the rest reads."""
    import glossunits
    if written is None:
        return glossunits.units(code, sentence, analysis=analysis, variety=variety, names=names,
                                register=register, bounds=bounds, translation_guard=True) or [], None
    text, to_bare, to_text = written
    wa = _on_written(analysis, to_text, text)
    us = glossunits.units(code, text, analysis=wa, variety=variety, names=names, register=register,
                          bounds=_bounds_on(bounds, to_text), translation_guard=True) or []
    return [_to_bare_spans(u, to_bare) for u in us], wa


_EN_LEMMAS = {}


def _lemmas_of(gloss, text):
    """A text's words and each one's headwords by the learner's dictionary's form rows (seemed: seem; screened:
    screen), casefolded."""
    import lookup
    c = lookup._conn(gloss)
    out = set()
    for t in re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)?", (text or "").casefold()):
        out.add(t)
        if t not in _EN_LEMMAS:
            hs = set()
            if c is not None:
                hs = {h.casefold() for (h,) in c.execute("SELECT e.headword FROM form f JOIN entry e ON e.id ="
                                                         " f.entry_id WHERE f.form = ?", (t,))}
            if len(_EN_LEMMAS) > 50000:
                _EN_LEMMAS.clear()
            _EN_LEMMAS[t] = hs
        out |= _EN_LEMMAS[t]
    return out


def _table_meanings(code, lemma):
    """The English meanings dict's translation tables give a head of several words (lib/tableheads.py)."""
    import tableheads
    try:
        H = tableheads.heads(code)
    except Exception:                   # noqa: BLE001
        return []
    rows = H.get(re.sub(r"\s+", "", lemma)) or [x for v in H.values() for x in v if x.get("head") == lemma]
    return [m for x in rows for m in x.get("meanings") or ()]


def _en_said(text):
    """An English text as the matcher reads it: casefolded, a hyphen between letters dropped (non-renewable:
    nonrenewable), a negative contraction opened (couldn't: could not, can't: can not, won't: will not)."""
    t = (text or "").casefold().replace("’", "'")
    t = re.sub(r"(?<=[^\W\d_])-(?=[^\W\d_])", "", t)
    t = re.sub(r"\b(ca|wo)n't\b", lambda m: {"ca": "can", "wo": "will"}[m.group(1)] + " not", t)
    return re.sub(r"n't\b", " not", t)


_SLOT = {"one's": "possessive", "someone's": "possessive", "oneself": "self", "one": "any", "someone": "any",
         "somebody": "any", "something": "any", "sth": "any", "sb": "any"}
_POSSESSIVE = {"my", "your", "his", "her", "its", "our", "their"}


def _table_confirmed(code, gloss, lemma, translations):
    """The meaning of the table head `lemma` that a translation of its sentence holds every word of, by lemma, or
    None: a head the translation does not say is no head here (نمایش دادن "flaunt" in "was screened").  A
    dictionary's slot (one's, oneself, someone) stands for any word of its kind."""
    texts = [_en_said(t) for t in translations if t and t.strip()]
    sets = []
    for t in texts:
        toks = re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)?", t)
        got = _lemmas_of(gloss, t) | {a + b for a, b in zip(toks, toks[1:])}    # non renewable: nonrenewable
        sets.append((got, set(toks)))

    def holds(x, got, toks):
        slot = _SLOT.get(x)
        if slot == "any":
            return True
        if slot == "possessive":
            return bool(toks & _POSSESSIVE) or any(y.endswith("'s") for y in toks)
        if slot == "self":
            return any(y.endswith(("self", "selves")) for y in toks)
        return x in got or bool(_lemmas_of(gloss, x) & got)
    for m in _table_meanings(code, lemma):
        ws = re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)?", _en_said(re.sub(r"\([^)]*\)", "", m)))
        if ws[:1] == ["to"] and len(ws) > 1:
            ws = ws[1:]
        if ws and any(x not in _SLOT for x in ws) and any(all(holds(x, got, toks) for x in ws)
                                                          for got, toks in sets):
            return m
    return None


_EN_PAST = {"was", "were", "had", "did", "wasn't", "weren't", "hadn't", "didn't", "used"}
_EN_PRESENT = {"am", "is", "are", "does", "has", "do", "isn't", "aren't", "doesn't", "don't", "hasn't", "'s", "'re",
               "'m", "will", "won't", "can", "can't"}     # Persian's present says the future too (won't you buy)


def _tense_read(gloss, text):
    """The one tense the finite verbs of an English text say: "past" (was, did, a form the learner's dictionary
    lists as a verb's past: seemed, ate), "present" (is, does, a third-person present: eats), or None where it
    says both or neither."""
    if gloss != "en" or not text:
        return None
    import lookup
    c = lookup._conn(gloss)
    seen = set()
    for t in re.findall(r"[a-z]+(?:'[a-z]+)?|'[a-z]+", text.casefold()):
        if t in _EN_PAST:
            seen.add("past")
        elif t in _EN_PRESENT:
            seen.add("present")
        elif c is not None and len(t) > 2 and t not in STOP.get(gloss, ()):
            notes = [set(re.split(r"[\s,]+", n or "")) for (n,) in c.execute(
                "SELECT f.note FROM form f JOIN entry e ON e.id = f.entry_id WHERE f.form = ? AND e.pos = 'verb'"
                " AND e.headword != ?", (t, t))]
            if any("past" in n and "participle" not in n for n in notes):
                seen.add("past")
            elif any({"present", "third-person"} <= n for n in notes):
                seen.add("present")
    return seen.pop() if len(seen) == 1 else None


def _settle_two_tenses(gloss, words, translation):
    """A verb units name with two forms ("he, she, present or past continuous": a shape of two tenses no verb
    beside it settles) takes the one form whose tense the sentence's translation reads; with none, both stay."""
    import glossendings
    import glossphrase as P
    sep = " %s " % glossendings.NAMES.get(gloss, {}).get("or", "or")
    tense = None
    for w in words:
        for e in w.get("endings") or ():
            name = e.get("name") or ""
            if e.get("key") != "form" or sep not in name:
                continue
            if tense is None:
                tense = _tense_read(gloss, translation) or ""
            if not tense:
                return
            head, _, tail = name.partition(sep)
            first = P._split(head)
            persons = [b for b in first if (P._read(b) or {}).get("person")]
            rest = P._split(tail)
            alts = [first, rest if rest and (P._read(rest[0]) or {}).get("person") else persons + rest]

            def says(alt):
                t = " ".join(str((P._read(b) or {}).get("tense") or "") for b in alt)
                return "past" if "past" in t else "present" if "present" in t else None
            pick = [a for a in alts if says(a) == tense]
            if len(pick) != 1:
                continue

            def who(alt):
                return {(P._read(b) or {}).get("person") for b in alt} - {None}
            if len({frozenset(who(a)) for a in alts}) > 1:      # the person comes with the tense: the subject agrees
                you = bool(re.search(r"\byou\b", translation or "", re.I))
                if any("you" in str(p) for p in who(pick[0])) != you:
                    continue
            e["name"] = ", ".join(pick[0])


def _read_bare(code, gloss, sentence, chunks, variety, context, levels, earlier, written=None):
    import glossunits
    import glosssound
    context = context or {}
    got, use = _levels(code, gloss, variety, levels)
    analysis = _analysis(code, sentence, use)
    names = sorted((context.get("names") or ()))
    book = context.get("book_names") or {}      # the book's own names: {as the text writes it: its spelling}
    register = context.get("register") or ("spoken" if context.get("surface") == "video" else None)
    bounds = [(s, e) for s, e in chunks] if chunks else None    # units and groups never cross the page's cut
    translation = (context.get("translation") or {}).get(sentence, "") if isinstance(
        context.get("translation"), dict) else (context.get("translation") or "")
    if not translation and "translator" in use:
        import glosstranslate
        translation = glosstranslate.translate(code, gloss, [sentence])[0]
    names = sorted(set(names) | _latin_names(gloss, translation, code, sentence))   # units hears them in the sentence (Tom: تام)
    us, wa = _units_as_written(code, sentence, analysis, variety, written, names or None, register, bounds)
    spans = chunks or [[0, len(sentence)]]
    try:
        text, to_text = (sentence, None) if written is None else (written[0], written[2])
        spelt = _names_spelt(text, us, translation, to_text)
        if NAMES and NAME_BOOK and book:            # the sound line spells a name as the book does
            L = languages.get_or_default(code)
            fb = {lookup_fold(k, L): v for k, v in book.items()}
            for u in us:
                if u.get("kind") == "name" or u.get("sort") == "name":
                    word = " ".join(u.get("words") or ())
                    if lookup_fold(word, L) in fb and word in text:
                        spelt[word] = fb[lookup_fold(word, L)]
        english = translation if translation and gloss == "en" else None
        if written is None:
            line = glosssound.line(code, sentence, units=us, analysis=analysis, variety=variety,
                                   chunks=[[s, e] for s, e in spans], names=spelt or None, register=register,
                                   english=english)
        else:
            text, to_bare, to_text = written
            wus = glossunits.units(code, text, analysis=wa, variety=variety, names=names or None,
                                   register=register, bounds=_bounds_on(bounds, to_text), translation_guard=True) or []
            line = glosssound.line(code, text, units=wus, analysis=wa, variety=variety,
                                   chunks=[[to_text[s], to_text[e]] for s, e in spans], names=spelt or None,
                                   register=register, english=english)
            line = dict(line, pieces=[_to_bare_spans(p, to_bare) for p in line.get("pieces") or ()])
    except Exception:                   # noqa: BLE001  no sound line: tr stays empty, and the landing says so
        line = {"chunks": [{} for _ in spans], "pieces": []}
    tspans = _tspans(translation)
    tw = [re.sub(r"['’]s$", "", translation[a:b].casefold()) for a, b in tspans]   # Sami's names Sami
    linked = _model_links(code, gloss, sentence, us, translation, tspans) if translation and "sentence" in use else {}
    for i, u in enumerate(us):
        u["_links"] = linked.get(i, set())
    ctx = {"sentence": sentence, "analysis": analysis, "use": use,
           "folds": _content_folds(code, sentence),
           "translation": translation, "tw": tw,
           "earlier": earlier if earlier is not None else {},
           "region": {lookup_fold(n, languages.get_or_default(code)) for n in context.get("names") or ()},
           "frequent": {lookup_fold(n, languages.get_or_default(code)) for n in context.get("book_names") or ()},
           "units": us}
    words, of_unit = [], []
    table_ts = None
    for u in us:
        refused = False
        if u.get("source") == "translation table":      # kept only where a translation says one of its meanings
            if table_ts is None:
                table_ts = [translation]
                if TWO_TRANSLATORS and translation and "translator" in use and not context.get("translation"):
                    import glosstranslate
                    table_ts += [glosstranslate.translate(code, gloss, [sentence], provider=pid)[0]
                                 for pid in glosstranslate.others(code, gloss)]
            refused = _table_confirmed(code, gloss, u.get("lemma") or "", table_ts) is None
        w, _end = _choose(code, gloss, variety, u, ctx)
        if refused:
            subs = _split(code, gloss, variety, u, ctx, always=True)
            if subs:
                of_unit.append(list(range(len(words), len(words) + len(subs))))
                words.extend(subs)
                continue
        subs = _split(code, gloss, variety, u, ctx) if not w["equivalent"] and w.get("marker") is None else []
        of_unit.append(list(range(len(words), len(words) + (len(subs) or 1))))
        words.extend(subs or [w])
    _settle_two_tenses(gloss, words, translation)
    if NEG_KEPT:
        _mark_negations(code, words)
    if SAME_CLAUSE:
        _mark_clause_ends(sentence, words)
    pieces = line.get("pieces") or []
    for w in words:                     # each word's sound, for a name no source explains
        said = [p.get("tr") or p.get("sound") or "" for p in pieces
                if p.get("span") and w["span"][0] <= p["span"][0] < w["span"][1]]
        w["said"] = re.sub(r"-(e|ye|i)$", "", " ".join(x for x in said if x and x != "…"))
    if SAME_SCRIPT_SPELLING and (_one_script(code, gloss) or
                                 (EN_AS_WRITTEN and languages.get_or_default(code).code.split(".")[0] == "en")):
        for w in words:                 # en-tr 67, 123: «ˈwɑrən smɪθ», «ðɛrz» -- a word that stands as itself in a
            w["as_written"] = True      # gloss of the same script stands by its spelling, never its sound
    if NAME_FROM_TRANSLATION and translation and not _one_script(code, gloss) and \
            languages.get_or_default(code).code.split(".")[0] == "en":
        _names_from_translation(gloss, words, translation)
    try:
        if written is None:
            groups = glossunits.groups(code, sentence, analysis=analysis, variety=variety, register=register,
                                       names=names or None, bounds=bounds, translation_guard=True) or []
        else:
            groups = [_to_bare_spans(g, written[1]) for g in
                      glossunits.groups(code, written[0], analysis=wa, variety=variety, register=register,
                                        names=names or None, bounds=_bounds_on(bounds, written[2]),
                                        translation_guard=True) or []]
    except Exception:                   # noqa: BLE001
        groups = []
    groups = [dict(g, units=[k for i in g.get("units") or () if i < len(of_unit) for k in of_unit[i]])
              for g in groups]          # a unit read in its words is its words in the group
    for w in words:
        w["deprel"] = _deprel_at(analysis, w["span"])
        w["_ud"] = [sorted(x, key=str) for x in _ud_at(analysis, w["span"])]   # lists: the word goes out as JSON
    _verb_groups(code, gloss, variety, words, groups, ctx)
    if EN_AGREE_SEAM and languages.get_or_default(code).code.split(".")[0] == "en":
        import glossphrase
        if hasattr(glossphrase, "agree"):       # entext: an article, possessive or demonstrative takes its noun's
            glossphrase.agree(gloss, words, analysis, translation=translation or None)
            # gender and number (the translation the article's gender witness); be and have by the parse
    if spans:
        words.extend(_pieces_elsewhere(code, gloss, variety, words, spans, ctx))
    level = [n for n in got.names() if n in use]
    claimed_all = _claimed_all(gloss, words, translation, tspans, tw) if translation else {}
    out, taken = [], set()               # the translation's words a chunk's span already says
    two = None                          # a second translator's translation: a chunk may take its span from it
    if TWO_TRANSLATORS and translation and "translator" in use and not context.get("translation"):
        import glosstranslate
        for pid in glosstranslate.others(code, gloss):
            t2 = glosstranslate.translate(code, gloss, [sentence], provider=pid)[0]
            if t2 and t2.strip() and t2.strip() != translation.strip():
                sp2 = _tspans(t2)
                two = {"t": t2, "spans": sp2, "tw": [re.sub(r"['’]s$", "", t2[a:b].casefold()) for a, b in sp2],
                       "taken": set(), "by": pid,      # the sentence model's links are the first translation's
                       "words": [dict(w, unit={k: v for k, v in w["unit"].items() if k != "_links"})
                                 for w in words]}
                break
    plan = plan2 = None                 # L1: the translation divided among the chunks at once
    refused_from = len(REFUSED_PIECES)
    took = {}                           # chunk -> its piece of the first translation, where the rule took it
    if DIVIDE and translation and len(spans) <= DIVIDE_MAX:     # more chunks: chunk by chunk, as before
        chunk_of = {i: j for j, (s, e) in enumerate(spans) for i, w in enumerate(words) if s <= w["span"][0] < e}
        chunks_mine = [[i for i, c in chunk_of.items() if c == j] for j in range(len(spans))]

        def second_of(j):
            def second(chunk=sentence[spans[j][0]:spans[j][1]]):
                import glosstranslate
                try:
                    return glosstranslate.translate(code, gloss, [chunk.strip()])[0]
                except Exception:       # noqa: BLE001  no second witness
                    return ""
            return second
        sec = second_of if "translator" in use else None
        claimed_div = _sentence_claims(gloss, words, chunk_of, translation, tspans, tw, sec)
        meanings = [[clean(w["equivalent"]) for i, w in enumerate(words) if chunk_of.get(i) == j
                     and w["unit"]["kind"] != "grammar" and clean(w.get("equivalent") or "")]
                    for j in range(len(spans))]
        aligned = _plugin_aligners(code, gloss, sentence, spans, translation, tspans, meanings)
        full = dict(claimed_div)
        plan = _divide(gloss, words, chunks_mine, translation, tspans, tw, claimed_div, aligned)
        settled = _settled(full, plan, chunk_of, tw)
        settled2 = None
        if two is not None:
            claimed_two = _sentence_claims(gloss, two["words"], chunk_of, two["t"], two["spans"], two["tw"], None)
            full2 = dict(claimed_two)
            plan2 = _divide(gloss, two["words"], chunks_mine, two["t"], two["spans"], two["tw"], claimed_two)
            settled2 = _settled(full2, plan2, chunk_of, two["tw"])
        pool = []                       # 6.M.1: the beam's next answers and the clauses' translation, each divided
        for got3 in _pool(code, gloss, sentence, translation, use, [list(x) for x in spans]):
            t3 = got3["text"]
            sp3 = _tspans(t3)
            m = {"t": t3, "spans": sp3, "tw": [re.sub(r"['’]s$", "", t3[a:b].casefold()) for a, b in sp3],
                 "by": "%s:%s" % (got3["by"], got3["how"]),
                 "words": [dict(w, unit={k: v for k, v in w["unit"].items() if k != "_links"}) for w in words]}
            m["claimed"] = _sentence_claims(gloss, m["words"], chunk_of, t3, sp3, m["tw"], None)
            full3 = dict(m["claimed"])
            m["plan"] = _divide(gloss, m["words"], chunks_mine, t3, sp3, m["tw"], m["claimed"])
            m["settled"] = _settled(full3, m["plan"], chunk_of, m["tw"])
            pool.append(m)
    flag_memo = {}                      # attribute's answer for this sentence, asked once (FLAGGED_WRITE)
    flag_memo2 = {}                     # the same on the second translation (FLAGGED_SECOND)
    for j, (s, e) in enumerate(spans):
        mine = [i for i, w in enumerate(words) if s <= w["span"][0] < e]
        parts, vocs = [], []
        order = _ordered(mine, words, groups)
        said = {i: _phrase(gloss, words[i]) for i in order}
        if translation:                 # a name as the translation spells it (Flitwick, not فلیتویک nor Filitvik)
            tcase = [translation[a:b] for a, b in tspans]
            for i in order:
                w = words[i]
                if w["evidence"]["chose"] == "name" or (not w["equivalent"] and w["unit"]["kind"] != "grammar"
                                                        and w.get("marker") is None):
                    ks = sorted(_claims(gloss, w, tw, tcase))
                    if ks and len(ks) <= 3:
                        said[i] = " ".join(tcase[k] for k in ks)
                        w["named"] = True
                        w["spelt"], w["spelt_by"] = said[i], "translation"
        for i in order if NAMES and NAME_BOOK and book else ():   # the book's spelling, the sentence's none
            got = _book_spelling(code, words[i], book)
            if got:
                said[i], words[i]["named"], words[i]["spelt"], words[i]["spelt_by"] = got, True, got, "book"
        order = _learner_rules(code, gloss, order, words, said)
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
        sounds = {i: _word_sound(code, words[i]) if _says_sound(code) else "" for i in mine}
        if VOC_LINE_SOUND and written is None:  # (d) 95 دایم: no head sound (the dictionary says دائم), the word as
            for i in mine:                      # the chunk's line said it, where the lemma is the word itself
                w = words[i]
                if not sounds[i] and _says_sound(code) and \
                        " ".join(w["unit"].get("words") or ()) == w["lemma"]:
                    sounds[i] = next((p.get("sound") or p.get("tr") or "" for p in line.get("pieces") or ()
                                      if list(p.get("span") or ()) == list(w["span"])), "")
        lc = (line.get("chunks") or [{}] * len(spans))[j] if j < len(line.get("chunks") or ()) else {}
        en = _joined(parts)
        en = re.sub(r"\b(if|se) (?=\1\b)", "", en)     # eğer söylersem: "if" once, from the word or the verb
        if gloss == "en":               # i suoi amici: "his friends", never "the his friends"
            en = re.sub(r"\b(?:[Tt]he|[Aa]n?) (my|your|his|her|its|our|their|his/her)\b", r"\1", en)
        en_from = "part" if changed else "composed"
        agreed, from_two, confirmed = False, None, {}
        got2 = None
        composed_en, composed_from = en, en_from     # what a refused span falls back to
        two_by = two["by"] if two is not None else None
        if translation:
            def second(chunk=sentence[s:e]):
                import glosstranslate
                try:
                    return glosstranslate.translate(code, gloss, [chunk.strip()])[0]
                except Exception:       # noqa: BLE001  no second witness
                    return ""
            confirm = None
            if plan is not None and CONFIRM:
                others = []         # the chunk's pieces in the pool's other translations, as folded words
                if two is not None and plan2 and j in plan2:
                    others.append(two["tw"][plan2[j][0]:plan2[j][1] + 1])
                others += [m["tw"][m["plan"][j][0]:m["plan"][j][1] + 1] for m in pool if j in m["plan"]]
                said_alone = []

                def alone_words(f=second):
                    if not said_alone and "translator" in use:
                        said_alone.append([x.casefold() for x in re.findall(r"[^\W_]+(?:['’][^\W_]+)?",
                                                                             f() or "")])
                    return said_alone[0] if said_alone else []
                agree_with = _agree_for(gloss, words, mine)
                confirm = (lambda k, others=others, aw=alone_words, ag=agree_with:
                           _kinds(gloss, j, k, mine, words, tw, aligned, others, aw, ag))
            if plan is not None and DIVIDE_MODE == "window":    # the claims settled, the span found as before
                got = _span_en(gloss, words, mine, spans, j, translation, tspans, tw, en,
                               second if "translator" in use else None, taken, settled, confirm)
                seeded = any(i in mine for who in settled.values() for i in who)
                if not got and confirm is not None and not seeded and j in plan:
                    # no word of the chunk claimed, nothing to seed a window: the division's own piece, on its
                    # confirmations (where a window was found and refused, never: it drops the edge words)
                    got = _span_accept(gloss, words, mine, j, *plan[j], settled, translation, tspans, tw, en,
                                       second if "translator" in use else None, None, confirm)
                confirmed = dict(CONFIRMED) if got else {}
                got2 = _span_en(gloss, two["words"], mine, spans, j, two["t"], two["spans"], two["tw"], en, None,
                                two["taken"], settled2) if two is not None else None
                if not got and not got2:
                    for m in pool:      # a further translation of the pool whose span the rule takes
                        g3 = _span_en(gloss, m["words"], mine, spans, j, m["t"], m["spans"], m["tw"], en, None,
                                      None, m["settled"])
                        if g3:
                            got2, two_by = g3, m["by"]
                            break
            elif plan is not None:      # the piece the division gave this chunk, under the span's rule
                before = collections.Counter(WHY_NO_SPAN)
                got = _span_accept(gloss, words, mine, j, *plan[j], claimed_div, translation, tspans, tw, en,
                                   second if "translator" in use else None, None, confirm) if j in plan else None
                confirmed = dict(CONFIRMED) if got else {}
                if got:
                    took[j] = plan[j]
                if j not in plan:
                    WHY_NO_SPAN["no piece in the division"] += 1
                elif got is None:       # what the rule refused, for the drives (never a page's)
                    lo, hi = plan[j]
                    REFUSED_PIECES.append({"chunk": j, "piece": translation[tspans[lo][0]:tspans[hi][1]],
                                           "words": [lo, hi], "translation": translation, "by": "first",
                                           "why": sorted(k for k in WHY_NO_SPAN if WHY_NO_SPAN[k] > before[k])})
                got2 = _span_accept(gloss, two["words"], mine, j, *plan2[j], claimed_two, two["t"], two["spans"],
                                    two["tw"], en, None) if two is not None and plan2 and j in plan2 else None
                if not got and not got2:
                    for m in pool:      # a further translation of the pool whose piece the rule takes
                        if j in m["plan"]:
                            g3 = _span_accept(gloss, m["words"], mine, j, *m["plan"][j], m["claimed"], m["t"],
                                              m["spans"], m["tw"], en, None)
                            if g3:
                                got2, two_by = g3, m["by"]
                                break
            else:
                got = _span_en(gloss, words, mine, spans, j, translation, tspans, tw, en,
                               second if "translator" in use else None, taken)
                got2 = _span_en(gloss, two["words"], mine, spans, j, two["t"], two["spans"], two["tw"], en, None,
                                two["taken"]) if two is not None else None
            if got:
                en, en_from = got, "span"
                if got2 and got2.casefold().strip() == got.casefold().strip():
                    agreed = True       # the two translators say the chunk alike: the stronger witness
                elif got2:              # the second says all the first does and a small word the chunk carries
                    w1 = re.findall(r"\w+", got.casefold())
                    extra = re.findall(r"\w+", got2.casefold())
                    for t in w1:
                        if t in extra:
                            extra.remove(t)
                    if (extra and len(extra) <= 2 and all(t in re.findall(r"\w+", got2.casefold()) for t in w1)
                            and set(extra) <= _carries(gloss, words, mine)):
                        en, from_two = got2, two_by
            elif got2:
                en, en_from, from_two = got2, "span", two_by     # the one translation dropped or merged the word
        if en_from == "span" and WRITE_GUARDS.get("vulgar") and _unmeant_vulgar(gloss, en, _guard_units(words, mine)):
            en, en_from, from_two = composed_en, composed_from, None     # B2: the translator's obscenity no unit means
        if en_from == "span" and not from_two:
            pick = _empty_span(gloss, en, got2, words, mine)
            if pick == "second":
                en, from_two = got2, two_by
            elif pick == "composed":
                en, en_from = composed_en, composed_from
        if FLAGGED_SECOND and en_from == "span" and not from_two and got2 and two is not None and \
                _second_confirms(code, gloss, sentence, spans, j, translation, tspans, tw, en, two, got2, flag_memo,
                                 flag_memo2):
            en, from_two = got2, two_by
        if REFUSE_FLAGGED and en_from == "span" and not from_two and translation and en:
            if "got" not in flag_memo:
                import glossscore
                t0 = time.time()
                try:
                    flag_memo["got"] = glossscore.attribute(code, gloss, sentence, [list(x) for x in spans],
                                                            translation, [list(t) for t in tspans])
                except Exception:   # noqa: BLE001
                    flag_memo["got"] = None
                ATTRIBUTE_SECONDS.append(time.time() - t0)
            got_a = flag_memo.get("got")
            if got_a and len(got_a.get("strength") or ()) == len(tspans):
                import glossscore
                A = [k for k, row in enumerate(got_a["strength"]) if j < len(row) and
                     row[j] >= glossscore.ATTRIBUTE_STRONG and row[j] == max(row)]
                ew = [x.casefold() for x in re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)?", en)]
                S = next((list(range(st, st + len(ew))) for st in range(len(tw)) if ew and tw[st:st + len(ew)] == ew),
                         None) or [k for k, w in enumerate(tw) if w in ew]
                if A and A != S:
                    r = _refuse_flagged(REFUSE_FLAGGED, translation, tspans, A, S, words, mine, composed_en)
                    if r and r[0]:
                        FLAG_REFUSED.append((sentence[s:e].strip(), en, r[0], r[1]))
                        en, en_from = r[0], (composed_from if r[1] == "composed" else r[1])
        if en_from == "span" and not from_two and translation and en and EDGE_GROW:
            if "got" not in flag_memo:
                import glossscore
                t0 = time.time()
                try:
                    flag_memo["got"] = glossscore.attribute(code, gloss, sentence, [list(x) for x in spans],
                                                            translation, [list(t) for t in tspans])
                except Exception:   # noqa: BLE001
                    flag_memo["got"] = None
                ATTRIBUTE_SECONDS.append(time.time() - t0)
            meant = set()
            for i3 in mine:
                for x in [words[i3].get("equivalent") or ""] + [a3.get("equivalent") or "" for a3 in
                                                                words[i3].get("alts") or ()]:
                    meant |= {y.casefold() for y in re.findall(r"[^\W\d_]+", x)}
            persons = set()
            for i2, w2 in enumerate(words):
                if i2 in mine:
                    continue
                for end2 in w2.get("endings") or ():
                    head = (end2.get("name") or "").split(",")[0].strip().casefold()
                    persons |= {x for x in head.split("/") if x in set().union(*_PRON)}
            en = _grow_span(translation, tspans, tw, j, en, settled if plan is not None else {}, set(mine),
                            flag_memo, meant, persons,
                            any(words[i3]["unit"].get("kind") == "name" or words[i3]["unit"].get("sort") == "name"
                                for i3 in mine), _own_person(words, mine), _has_verb(words, mine)) or en
            if SAME_CLAUSE:             # 47.6: growth never opens the span on the next clause's "and"
                en = _no_lead_conj(gloss, en, words, mine)
        if COMPLETE and en_from == "span" and en:      # A2 needs no translation: the second's span too
            en = _complete_span(gloss, en, [{"unit": words[i]["unit"], "phrase": said.get(i) or "",
                                             "verb": _verbish(words[i]), "word": words[i], "code": code}
                                            for i in sorted(mine, key=lambda i: words[i]["span"][0])])
        if SPAN_END and en_from == "span" and en:      # (7) 27, 126: the grown span keeps no next clause's first word
            en = _span_end_trim(en, [said.get(i) or "" for i in mine] + sorted(_own_said(words, mine))) or en
        if gloss == "en" and translation and en_from not in ("span", "words"):
            en = _third_person(en, translation, any("his" in [e.get("key") for e in words[i]["endings"]]
                                                    for i in mine))
        if WRITE and "writing" in use and en and en_from == "composed":
            others_w = set()
            if plan is not None:        # the division's pieces of the other chunks, the words claimed there and not here
                mine_set = set(mine)
                own_w = {tw[k] for k in range(plan[j][0], plan[j][1] + 1)} if j in plan else set()
                own_w |= {tw[k] for k, who in settled.items() if who & mine_set}
                others_w = {tw[k] for jj, (a, b) in plan.items() if jj != j for k in range(a, b + 1)
                            if settled.get(k) and not settled[k] & mine_set} - own_w
            if WRITE_OTHERS_BY_ATTRIBUTE and translation:
                if "got" not in flag_memo:
                    import glossscore
                    t0 = time.time()
                    try:
                        flag_memo["got"] = glossscore.attribute(code, gloss, sentence, [list(x) for x in spans],
                                                                translation, [list(t) for t in tspans])
                    except Exception:   # noqa: BLE001
                        flag_memo["got"] = None
                    ATTRIBUTE_SECONDS.append(time.time() - t0)
                got_a = flag_memo.get("got")
                if got_a and len(got_a.get("strength") or ()) == len(tspans):
                    others_w |= _attributed_elsewhere(got_a, tw, j)
            lead = _attribute_words(code, gloss, sentence, spans, j, translation, tspans, tw, flag_memo) \
                if LEAD_BY_ATTRIBUTE and translation else None
            got_w = _written(code, gloss, sentence, sentence[s:e].strip(), translation, words, mine, en, others_w, lead)
            if got_w:
                en, en_from = got_w, "written"
        if FLAGGED_WRITE and "writing" in use and en and en_from == "span" and translation and not from_two:
            got_f = _flagged_written(code, gloss, sentence, sentence[s:e].strip(), spans, j, translation, tspans, tw,
                                     en, words, mine, flag_memo)
            if got_f and got_f.casefold() != en.rstrip(" .!?;:,").casefold():
                en, en_from = got_f, "written"
        smoothed = False
        if "writing" in use and en and en_from not in ("span", "written", "words") and \
                _smooth_allowed(code, words, mine):
            sm = _smooth(code, gloss, en)      # a span is the translation's own words: never smoothed
            if sm and sm != en:
                en, smoothed = sm, True
        if NAMES and NAME_BOOK and book and translation and en:   # a span or a written gloss in the translator's
            tcase = [translation[a:b] for a, b in tspans]           # spelling of a name: the book's (Haggard: Hagrid)
            for i in mine:
                w = words[i]
                if w.get("spelt_by") == "book":
                    for k in sorted(_claims(gloss, w, tw, tcase)):
                        said = re.sub(r"['’]s$", "", tcase[k])      # Filch's: the name, its 's kept
                        if said != w["spelt"]:
                            en = re.sub(r"\b%s\b" % re.escape(said), w["spelt"], en)
        # the chunk's own punctuation at its end, as an LLM's `en` keeps it
        tail = re.search(r"[.!?:;،؟؛…»”\"]+$", sentence[s:e].strip())
        if tail and en:
            en += tail.group(0).replace("،", ",").replace("؟", "?").replace("؛", ";").replace("»", "”")
        weak = all(words[i]["evidence"]["weak"] for i in mine) if mine else True
        if any(words[i].get("unread") for i in mine):
            weak = True                 # a word nothing reads is left out: the phrase is not the whole chunk
        if en_from == "composed" and any(g.get("kind") == "ezafe" and g.get("sure") is False and
                                         any(i in mine for i in g.get("units") or ()) for g in groups):
            weak = True                 # an ezafe group the parse alone gives: never written as sure
        if en_from == "span" and any(words[i].get("learned") for i in mine):
            weak = True                 # a span resting on a word two witnesses gave and no dictionary: not sure
        for i in mine:                  # the vocabulary line, read against the chunk's final gloss
            w = words[i]
            meaning = None
            if (VOC_SENSE or VOC_DICT_FORM) and w["equivalent"] and w["unit"]["kind"] != "grammar":
                others = [words[k]["equivalent"] for k in mine if k != i and words[k]["equivalent"]]
                meaning = _voc_meaning(gloss, w, en, others, _listed_meanings(code, gloss, w, variety))
            v = _voc(code, w, sounds[i], meaning)
            if v:
                vocs.append(v)
        out.append({"tr": lc.get("tr") or "", "kana": lc.get("kana") or "", "en": en, "voc": "; ".join(vocs),
                    "evidence": {"v": EVIDENCE_V, "rules": RULES, "level": level, "words": mine,
                                 "en": {"from": en_from, "agree": sum(1 for i in mine
                                                                         if not words[i]["evidence"]["weak"]),
                                        **({"learned": [x for i in mine for x in words[i].get("learned") or ()]}
                                           if en_from == "span" and any(words[i].get("learned") for i in mine)
                                           else {}),
                                        **({"smoothed": True} if smoothed else {}),
                                        **({"translator": from_two} if from_two else {}),
                                        **({"agreed": True} if agreed else {}),
                                        **({"divided": True} if plan is not None and en_from == "span" else {}),
                                        **({"confirmed": confirmed} if confirmed and en_from == "span" and
                                           not from_two else {})},
                                 "tr": {"how": lc.get("sure") or ""}, "weak": weak}})
    if plan is not None and translation:    # elimination, counted only: both neighbours took their pieces and this
        stop = _stop(gloss)             # piece is all that is left between them (small words aside)
        for j in range(len(spans)):     # a chunk the division gave no piece: the words left between its neighbours'
            if j in plan or not any(words[i]["unit"]["kind"] != "grammar" for i in chunks_mine[j]) or \
                    any(n not in took for n in (j - 1, j + 1) if 0 <= n < len(spans)):
                continue
            if 0 <= j - 1 and 0 <= j + 1 < len(spans) and took[j - 1][1] < took[j + 1][0]:
                a, b = took[j - 1][1] + 1, took[j + 1][0] - 1
            elif j == 0 and 1 < len(spans) + 1 and (j + 1) in took:
                a, b = 0, took[j + 1][0] - 1
            elif j == len(spans) - 1 and (j - 1) in took:
                a, b = took[j - 1][1] + 1, len(tw) - 1
            else:
                continue
            while a <= b and tw[a] in stop:
                a += 1
            while b >= a and tw[b] in stop:
                b -= 1
            if a <= b:
                REFUSED_PIECES.append({"chunk": j, "piece": translation[tspans[a][0]:tspans[b][1]],
                                       "words": [a, b], "translation": translation, "by": "first",
                                       "why": ["no piece in the division"], "elimination": True})
        for x in REFUSED_PIECES[refused_from:]:
            if "elimination" in x:
                continue
            j = x["chunk"]
            if j not in plan or any(n not in took for n in (j - 1, j + 1) if 0 <= n < len(spans)):
                x["elimination"] = False
                continue
            lo, hi = plan[j]
            before = max([b for a, b in took.values() if b < lo] or [-1])
            after = min([a for a, b in took.values() if a > hi] or [len(tw)])
            x["elimination"] = all(tw[k] in stop for k in range(before + 1, after) if not lo <= k <= hi)
    for w in words:
        w["unit"] = {k: v for k, v in w["unit"].items() if k != "_links"}
        for k in ("shaped", "named", "unread", "copula_be"):     # the learner's rules' own marks: not the seam's
            w.pop(k, None)
    return {"words": words, "chunks": out, "level": level, "translation": translation}


def _repeated_names(code, variety, units):
    """The names a book or a video repeats that no dictionary has: a word units guess is a name (no entry, or a
    capital inside the sentence) in two sentences of the region at least.  Given back to units as `names=`, which
    makes the guess sure everywhere the word stands, the first time too."""
    import glossunits
    L = languages.get_or_default(code)
    seen = {}
    for u in units:
        try:
            got = glossunits.units(code, u["sentence"], variety=variety,
                                   bounds=[tuple(c["span"]) for c in u.get("chunks") or ()] or None) or []
        except Exception:               # noqa: BLE001  a sentence units cannot read names nothing
            continue
        for x in got:
            if x.get("kind") == "name" or x.get("sort") == "name" or (
                    x.get("kind") == "word" and not x.get("entry") and not x.get("sure")):    # in no dictionary
                for word in x.get("words") or ():
                    k = lookup_fold(word, L)
                    seen.setdefault(k, [word, set()])[1].add(u["key"])
    return sorted(w for w, keys in seen.values() if len(keys) >= 2)


def lookup_fold(word, L):
    import lookup
    return lookup._fold(word, L)


def gloss_units(code, gloss, units, variety=None, context=None, say=None, cancel=None, levels=None):
    """Gloss every chunk to do of these units (glossland.region's form).  -> [{"key", "address", "chunks": [{"j",
    "fa", "kana", "tr", "voc", "en", "evidence"}], "words": [WordChoice]}], one per unit, every chunk of each sentence
    in order; a chunk not to do carries its fa only.  `levels` keeps only these levels of what is installed (a
    drive at one level); `say(done, total)`, `cancel()` as glosslexicon.compile_words."""
    L = languages.get_or_default(code)
    earlier = {}
    out = []
    _got, use = _levels(code, gloss, variety, levels)
    if "translator" in use and not (context or {}).get("translation"):
        import glosstranslate           # every sentence to do translated in one go, kept for read_sentence
        todo_s = [_bare(code, u["sentence"])[0] for u in units if any(c["todo"] for c in u["chunks"])]
        glosstranslate.translate(code, gloss, todo_s, cancel=cancel)
        if TWO_TRANSLATORS:             # the second translator's too, in one go (one call, not one a sentence)
            for pid in glosstranslate.others(code, gloss)[:1]:
                glosstranslate.translate(code, gloss, todo_s, provider=pid, cancel=cancel)
    if not (context or {}).get("names"):
        context = dict(context or {}, names=_repeated_names(code, variety, units))
    if NAMES and NAME_BOOK and "translator" in use and not context.get("book_names"):
        tr = context.get("translation") if isinstance(context.get("translation"), dict) else None
        context = dict(context, book_names=book_names(code, gloss, units, variety, tr, context["names"]))
    for n, u in enumerate(units):
        if cancel is not None and cancel():
            break
        todo = [c for c in u["chunks"] if c["todo"]]
        if not todo:
            out.append({"key": u["key"], "address": u["address"],
                        "chunks": [{"j": c["j"], "fa": c["fa"]} for c in u["chunks"]], "words": []})
            continue
        r = read_sentence(code, gloss, u["sentence"], [c["span"] for c in u["chunks"]], variety, context, levels,
                          earlier)
        chunks = []
        for c, g in zip(u["chunks"], r["chunks"]):
            d = {"j": c["j"], "fa": c["fa"]}
            if c["todo"]:
                fields = ("kana", "tr", "voc", "en") if c["todo"] is True else tuple(c["todo"])
                for f in fields:
                    if f == "kana" and not L.reading:
                        continue
                    if f == "tr" and not _says_sound(code) and not g["tr"]:
                        continue
                    d[f] = g[f]
                d["evidence"] = g["evidence"]
            chunks.append(d)
        out.append({"key": u["key"], "address": u["address"], "chunks": chunks, "words": r["words"]})
        if say is not None:
            say(n + 1, len(units))
    return out


def choose_at(code, gloss, sentence, span, variety=None, context=None, levels=None):
    """The word or unit at `span` of `sentence`, chosen in that sentence.  -> WordChoice, or None where no word is
    there."""
    r = read_sentence(code, gloss, sentence, None, variety, context, levels)
    for w in r["words"]:
        if w["span"][0] <= span[0] < w["span"][1] or any(a <= span[0] < b for a, b in w["unit"]["pieces"]):
            w = dict(w)
            w["sound"] = _word_sound(code, w)
            w["voc"] = _voc(code, w, w["sound"])
            return w
    return None


def landable(glossed):
    """The seam's answer as glossland.land takes it: each chunk its fa and the four fields, nothing else."""
    out = []
    for u in glossed:
        out.append(dict(u["address"], chunks=[{k: v for k, v in c.items() if k in ("fa", "kana", "tr", "voc", "en")}
                                              for c in u["chunks"]]))
    return out
