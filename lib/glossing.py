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
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import languages                                                # noqa: E402

# The witnesses of the chooser, by the names the record of evidence keeps (docs/glossing.md "The record").
WITNESSES = ("unit", "grammar", "pos", "government", "neighbours", "translation", "links", "nearness", "field",
             "earlier", "frequency", "first", "model")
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
           "first": 0.3}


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


def _form(gloss, lemma, pos, want):
    """`lemma` in the form `want` (a set of the dictionary's form tags: {"past"}, {"plural"}, {"present", "third-person",
    "singular"}) by the learner's language's own dictionary, or the lemma where it lists none."""
    key = (gloss, lemma, pos, frozenset(want))
    if key in _FORMS:
        return _FORMS[key]
    import lookup
    out = lemma
    c = lookup._conn(gloss)
    if c is not None and want:
        rows = c.execute("SELECT f.form, f.note FROM form f JOIN entry e ON e.id = f.entry_id WHERE e.headword = ?"
                         " AND (? = '' OR e.pos = ?) ORDER BY f.rowid", (lemma, pos, pos)).fetchall()
        for form, note in rows:
            tags = set(re.split(r"[\s,]+", note or ""))
            if want <= tags and not tags & {"archaic", "obsolete", "participle"} - want:
                out = form
                break
    if len(_FORMS) > 20000:
        _FORMS.clear()
    _FORMS[key] = out
    return out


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
    if len(_VARS) > 50000:
        _VARS.clear()
    _VARS[key] = out
    return out


def _same(gloss, a, b):
    """Is the translation's word `b` a form of the candidate's content word `a`?"""
    a, b = a.casefold(), b.casefold()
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


# --------------------------------------------------------------------- choosing one unit
def _candidates(code, gloss, variety, u):
    import glosslexicon
    kind = u["kind"] if u["kind"] in glosslexicon.KINDS else None
    ss = glosslexicon.senses(code, gloss, u["lemma"], variety=variety, kind=kind)
    if not ss and u.get("words") and len(u["words"]) == 1 and u["words"][0] != u["lemma"]:
        ss = glosslexicon.senses(code, gloss, u["words"][0], variety=variety)
    out = []
    for s in ss:
        for e in s["equivalents"][:3]:
            out.append({"sense": s, "eq": e})
    return out


def _fold_any(s):
    return (s or "").casefold().replace("\u200c", "")


def _vote(cands, u, upos, sent_folds, translation, earlier, use, use_gloss="en"):
    """Each candidate's score and the witnesses that spoke for it."""
    entry = (u.get("entry") or {}).get("id")
    total = 0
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
        nb = s.get("neighbours") or {}
        me = {_fold_any(x) for x in (u.get("words") or [])}
        hits = [f for f in sent_folds if f in nb and f not in me]
        if hits:
            w.append(("neighbours", WEIGHTS["neighbours"] * min(1.0, math.log1p(sum(nb[f] for f in hits)) / 3),
                      " ".join(hits[:3])))
        if translation:
            # a candidate that names more of the translation's words says more of it ("ice cream" over "ice")
            hit = _found(use_gloss, e["text"], translation)
            if hit:
                w.append(("translation", WEIGHTS["translation"] + 0.3 * (len(hit) - 1), e["text"]))
            linked = (u.get("_links") or set())
            if not (linked and set(hit) & linked):      # the links show one of its words, the rest beside it
                hit = _found(use_gloss, e["text"], translation, linked) if linked else []
            if hit:
                w.append(("links", WEIGHTS["links"] + 0.3 * (len(hit) - 1), e["text"]))
        if earlier.get(u["lemma"]) == e["text"]:
            w.append(("earlier", WEIGHTS["earlier"], e["text"]))
        human = sum(p["count"] for p in e["proof"] if p["kind"] == "human")
        if human or s["share"]:
            w.append(("frequency", WEIGHTS["frequency"] * (0.5 * s["share"] + 0.5 * min(1.0, math.log1p(human) / 4)),
                      "%d sentences" % human))
        score = sum(x[1] for x in w)
        score += 0.25 * (7 - e["trust"]) / 6 + 0.1 * (e["agree"] - 1)
        score -= 0.05 * s["n"] + 0.02 * e["rank"]
        if any(t in (s["labels"] or "") for t in STALE):
            score -= 1.0
        c["score"], c["witnesses"] = score, w
        total += 1
    return cands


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
    mark = MARKERS.get(languages.get_or_default(code).code, {}).get(u["lemma"])
    if mark is not None and u["kind"] == "grammar":
        w = _word(u, None, [], "grammar", endings, upos)
        w["marker"] = mark
        return w, endings
    if u.get("sort") == "name" or (upos == "PROPN" and u["kind"] == "word"):
        return _word(u, None, [], "name", endings, upos), endings
    cands = _candidates(code, gloss, variety, u)
    u_subj = _has_subject(analysis, u["span"])
    cands = [c for c in cands if c["eq"]["text"]]
    if u["kind"] == "grammar":
        cands = [c for c in cands if len(clean(c["eq"]["text"]).split()) <= 2 and c["eq"]["trust"] <= 3]
    if not cands:
        return _word(u, None, [], "none", endings, upos), endings
    _vote(cands, u, upos, ctx["folds"], ctx.get("tw") or [], ctx["earlier"], use, gloss)
    cands.sort(key=lambda c: -c["score"])
    best = cands[0]
    chose = "grammar" if u["kind"] == "grammar" else ("unit" if u["kind"] != "word" else "sense")
    if not best["witnesses"]:
        chose = "first" if chose == "sense" else chose
    ctx["earlier"][u["lemma"]] = best["eq"]["text"]
    w = _word(u, best, cands, chose, endings, upos)
    w["has_subject"] = u_subj
    w["parsed"] = analysis is not None
    return w, endings


def _split(code, gloss, variety, u, ctx):
    """A unit of several words that no source explains (it.wiktionary's «un giorno» with no short meaning) is read in
    its words, each as the units lane reads a word alone -> [WordChoice], or [] where that explains nothing either."""
    import glossunits
    pieces = u.get("pieces") or ()
    if len(pieces) < 2:
        return []
    sentence, out = ctx["sentence"], []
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
            out.append(w)
    return out if any(w["equivalent"] or w.get("marker") is not None for w in out) else []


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
        if len(alts) >= 4:
            break
    kinds = {w["w"] for w in wit}
    proofs = {p["kind"] for p in best["eq"]["proof"]} if best else set()
    rival = next((c for c in cands[1:] if clean(c["eq"]["text"]).casefold() != clean(best["eq"]["text"]).casefold()),
                 None) if best else None
    margin = (best["score"] - rival["score"]) if best and rival else (9.0 if best else 0.0)
    return {"span": list(u["span"]), "unit": u, "lemma": u["lemma"], "upos": upos,
            "sense": ({"id": sense["id"], "definition": sense["definition"], "labels": sense["labels"],
                       "source": sense["origin"]} if sense else None),
            "equivalent": best["eq"]["text"] if best else "",
            "explanation": "", "alts": alts, "endings": endings, "sound": "", "voc": "",
            "how": _how(chose, wit, best),
            "evidence": {"v": EVIDENCE_V, "chose": ("sense:%s" % sense["id"]) if sense and chose in ("sense", "unit")
                         else chose, "witnesses": wit, "agree": len(kinds - {"first"}) + (len(proofs) > 1),
                         "weak": (not (kinds - {"first", "unit"})) or margin < 0.3,
                         "margin": round(margin, 3), "trust": best["eq"]["trust"] if best else None,
                         "proofs": sorted(proofs)}}


def _how(chose, wit, best):
    if chose == "name":
        return "a name"
    if chose == "none" or not best:
        return "nothing in the dictionaries"
    said = {"unit": "the unit's own entry", "pos": "its part of speech", "neighbours": "the words beside it",
            "translation": "the translation uses it", "links": "the sentence model links it to the translation",
            "earlier": "chosen earlier in this text",
            "frequency": "the commonest in human translations"}
    parts = [said[w["w"]] for w in sorted(wit, key=lambda w: -w["weight"]) if w["w"] in said]
    return "; ".join(parts) if parts else "the dictionary's first sense"


# --------------------------------------------------------------------- composing a chunk
PREFIX_KEYS = ("my", "your", "his", "our", "your-pl", "their", "to", "in", "from", "of", "with", "without", "like",
               "by", "when", "while", "if")
PERSON_KEYS = ("I", "you", "he", "we", "you-pl", "they")
SUBJECTS = {"I", "you", "he, she", "we", "you (pl.)", "they", "io", "tu", "lui, lei", "noi", "voi", "loro"}


def clean(eq):
    """An equivalent as a gloss writes it: the parentheses and the dictionary's stops off ("with (someone)" -> "with",
    "what?" -> "what")."""
    t = re.sub(r"\s*[\(\[][^()\[\]]*[\)\]]", "", eq or "").strip()
    return t.strip(" ?!.;:,") or (eq or "").strip()


def _phrase(gloss, w):
    """One unit's part of `en`: its equivalent, put in the form its endings name, the endings that a learner's
    language writes before a word (my, to, in) before it."""
    eq = clean(w["equivalent"])
    if w.get("marker") is not None:
        return w["marker"]
    if not eq:
        if w["unit"]["kind"] != "grammar" and w.get("said"):
            return w["said"][:1].upper() + w["said"][1:]          # a name, or a word no source explains: its sound
        return ""
    if w["unit"]["kind"] == "grammar":
        return re.sub(r"^to ", "", eq) if gloss == "en" else eq
    keys = [e.get("key") for e in w["endings"]]
    names = [e.get("name") or "" for e in w["endings"]]
    pos = (w["sense"] or {}).get("source") and ""
    verb = eq.lower().startswith("to ") or w["upos"] in ("VERB", "AUX") or w["unit"]["kind"] in (
        "compound-verb", "split-verb")
    core = re.sub(r"^to ", "", eq) if gloss == "en" else eq
    before = []
    if verb:
        form = next((n for k, n in zip(keys, names) if k == "form"), "")
        bits = [b.strip() for b in form.split(",")] if form else []
        subj = next((b for b in bits if b in SUBJECTS or ", ".join(bits[:2]) in SUBJECTS), "")
        if ", ".join(bits[:2]) in SUBJECTS:
            subj = ", ".join(bits[:2])
        if not subj:                    # a person ending of its own (Turkish: koy-du-m), not inside a "form"
            subj = next((n for k, n in zip(keys, names) if k in PERSON_KEYS and n in SUBJECTS), "")
        past = any(re.search(r"\b(past|p\.r\.|passato|perfect|perfetto|imperfect|imperf\.)", b) for b in bits) or \
            "past" in keys
        if gloss == "en" and " " not in core:
            if past:
                core = _form("en", core, "verb", {"past"})
            elif subj in ("he, she",):
                core = _form("en", core, "verb", {"present", "third-person", "singular"})
        neg = "negative" in keys or "not" in keys
        if neg:
            core = ("not " if gloss != "en" else "not ") + core if gloss != "it" else "non " + core
        third = subj in ("he, she", "they", "lui, lei", "loro")
        # a first or second person is said (Persian and Turkish drop the pronoun); a third only where the parse shows
        # the sentence gives the verb no subject of its own
        if subj and not w.get("has_subject") and (not third or w.get("parsed")):
            before.append({"he, she": "he/she", "lui, lei": "lui/lei"}.get(subj, subj))
    else:
        if "plural" in keys and gloss == "en" and " " not in core:
            core = _form("en", core, "noun", {"plural"})
        if "indefinite" in keys:
            before.append("a" if gloss == "en" else "un")
    # the endings nearest the stem are said nearest the word: kenar-ı-na "to his edge", not "his to edge"
    for k, n in reversed(list(zip(keys, names))):
        if k in PREFIX_KEYS and n:
            before.append(n.split(",")[0].strip())
    if w.get("of") and gloss in ("en", "it"):
        before.insert(0, "of" if gloss == "en" else "di")
    return " ".join(before + [core]).strip()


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


def _voc(code, w, sound):
    """One unit's \\dw line: the lemma, how the lemma is said (a language with a transliteration), its meaning, and the
    endings named after it -- '' for a grammar word, a name, or a word nothing explained."""
    import texesc
    if w["unit"]["kind"] == "grammar" or not w["equivalent"]:
        return ""
    esc = getattr(texesc, "escape", None) or (lambda s: s)
    head = w["lemma"]
    said = sound if languages.get_or_default(code).require_tr else ""
    line = "\\dw{%s}{%s} %s" % (head, said, esc(clean(w["equivalent"])))
    for e in w["endings"]:
        lab = (e.get("label") or e.get("piece") or "").strip()
        if lab and e.get("name") and e.get("key") not in ("form",):
            line += "; \\textit{%s} %s" % (esc(lab if lab.startswith("-") else "-" + lab), esc(e["name"]))
        elif e.get("key") == "form" and e.get("name"):
            line += " (%s)" % esc(e["name"])
    return line


def _head_sound(code, lemma):
    import lookup
    try:
        h = lookup.entry_of(code, lemma)
    except Exception:                   # noqa: BLE001
        h = None
    return (h or {}).get("head_sound") or ""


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
    text = sentence
    sentence, to_bare, to_text = _bare(code, text)
    if chunks:
        chunks = [[to_bare[s], to_bare[e]] for s, e in chunks]
    r = _read_bare(code, gloss, sentence, chunks, variety, context, levels, earlier)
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


def _name_like(said, word):
    """Is the translation's word the name said `said` (hari ~ Harry, tom ~ Tom)?  Letters folded, vowels and doubled
    letters left out, the skeletons near."""
    import difflib
    import unicodedata

    def skel(x):
        x = unicodedata.normalize("NFKD", x.casefold())
        x = "".join(ch for ch in x if ch.isalpha() and not unicodedata.combining(ch))
        x = x.replace("sh", "š").replace("ch", "č").replace("kh", "x").replace("w", "v").replace("y", "i")
        x = re.sub(r"(.)\1+", r"\1", x)
        return x[:1] + re.sub(r"[aeiouāēīōū]", "", x[1:])
    a, b = skel(said), skel(word)
    return bool(a and b) and (a == b or difflib.SequenceMatcher(None, a, b).ratio() >= 0.6)


def _claims(gloss, w, tw, tcase):
    """The translation's words a chosen word stands for: its chosen equivalent where the links or the translation
    show it, else an alternative the links show; a name, the capitalised word that sounds like it."""
    linked = w["unit"].get("_links") or set()
    if w["evidence"]["chose"] == "name" or (not w["equivalent"] and w.get("said")):
        said = w.get("said") or ""
        surface = " ".join(w["unit"].get("words") or ())
        return {k for k, t in enumerate(tcase) if t[:1].isupper() and (
            t.casefold() == surface.casefold() or _name_like(said or surface, t))}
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
        return set(_found(gloss, w["equivalent"], tw))
    return set()


def _span_en(gloss, words, mine, spans, j, translation, tspans, tw):
    """The part of the sentence's translation that answers chunk j, where its content words agree with what the
    lexicon holds for the chunk's units -> the text, or None (`composed` stands)."""
    stop = _stop(gloss)
    tcase = [translation[a:b] for a, b in tspans]
    claimed = {}
    for i, w in enumerate(words):
        if w["unit"]["kind"] == "grammar" or w.get("marker") is not None:
            continue
        for k in _claims(gloss, w, tw, tcase):
            claimed.setdefault(k, set()).add(i)
    mine_set = set(mine)
    ks = sorted(k for k, who in claimed.items() if who & mine_set)
    if not ks:
        return None
    lo, hi = ks[0], ks[-1]
    # the articles and possessives just before the span go with it, where no other chunk claims them
    while lo > 0 and tw[lo - 1] in LEADS.get(gloss, ()) and lo - 1 not in claimed and hi - lo < 12:
        lo -= 1
    # a grammar word of the chunk (در "in") pulls its own word in, where it stands just before the span
    for i in mine:
        w = words[i]
        if w["unit"]["kind"] != "grammar" or not w["equivalent"] or w.get("marker") is not None:
            continue
        first = clean(w["equivalent"]).casefold().split()[:1]
        for k in range(lo - 1, max(-1, lo - 4), -1):
            if first and tw[k] == first[0]:
                lo = k
                break
    content_units = [i for i in mine if words[i]["unit"]["kind"] != "grammar" and (words[i]["equivalent"] or
                                                                                    words[i]["evidence"]["chose"] == "name")]
    covered = {i for k in range(lo, hi + 1) for i in claimed.get(k, ()) if i in mine_set}
    for k in range(lo, hi + 1):
        who = claimed.get(k)
        if who and not who & mine_set:
            return None                 # a word of another chunk's inside this span: the cut does not match
        if not who and tw[k] not in stop:
            return None                 # a content word nothing of this chunk explains
    if content_units and len(covered) * 2 < len(content_units):
        return None
    text = translation[tspans[lo][0]:tspans[hi][1]]
    if j > 0 and text[:1].isupper() and text.split()[0].casefold() in stop and text.split()[0] != "I":
        text = text[:1].lower() + text[1:]
    return text


def _read_bare(code, gloss, sentence, chunks, variety, context, levels, earlier):
    import glossunits
    import glosssound
    context = context or {}
    got, use = _levels(code, gloss, variety, levels)
    analysis = _analysis(code, sentence, use)
    us = glossunits.units(code, sentence, analysis=analysis, variety=variety) or []
    spans = chunks or [[0, len(sentence)]]
    try:
        line = glosssound.line(code, sentence, units=us, analysis=analysis, variety=variety,
                               chunks=[[s, e] for s, e in spans])
    except Exception:                   # noqa: BLE001  no sound line: tr stays empty, and the landing says so
        line = {"chunks": [{} for _ in spans], "pieces": []}
    translation = (context.get("translation") or {}).get(sentence, "") if isinstance(
        context.get("translation"), dict) else (context.get("translation") or "")
    if not translation and "translator" in use:
        import glosstranslate
        translation = glosstranslate.translate(code, gloss, [sentence])[0]
    tspans = _tspans(translation)
    tw = [translation[a:b].casefold() for a, b in tspans]
    linked = _model_links(code, gloss, sentence, us, translation, tspans) if translation and "sentence" in use else {}
    for i, u in enumerate(us):
        u["_links"] = linked.get(i, set())
    ctx = {"sentence": sentence, "analysis": analysis, "use": use,
           "folds": _content_folds(code, sentence),
           "translation": translation, "tw": tw,
           "earlier": earlier if earlier is not None else {}}
    words, of_unit = [], []
    for u in us:
        w, _end = _choose(code, gloss, variety, u, ctx)
        subs = _split(code, gloss, variety, u, ctx) if not w["equivalent"] and w.get("marker") is None else []
        of_unit.append(list(range(len(words), len(words) + (len(subs) or 1))))
        words.extend(subs or [w])
    pieces = line.get("pieces") or []
    for w in words:                     # each word's sound, for a name no source explains
        said = [p.get("tr") or p.get("sound") or "" for p in pieces
                if p.get("span") and w["span"][0] <= p["span"][0] < w["span"][1]]
        w["said"] = re.sub(r"-(e|ye|i)$", "", " ".join(x for x in said if x and x != "…"))
    try:
        groups = glossunits.groups(code, sentence, analysis=analysis, variety=variety) or []
    except Exception:                   # noqa: BLE001
        groups = []
    groups = [dict(g, units=[k for i in g.get("units") or () if i < len(of_unit) for k in of_unit[i]])
              for g in groups]          # a unit read in its words is its words in the group
    level = [n for n in got.names() if n in use]
    out = []
    for j, (s, e) in enumerate(spans):
        mine = [i for i, w in enumerate(words) if s <= w["span"][0] < e]
        parts, vocs = [], []
        for i in _ordered(mine, words, groups):
            w = words[i]
            p = _phrase(gloss, w)
            if p:
                parts.append(p)
        for i in mine:
            w = words[i]
            snd = _head_sound(code, w["lemma"]) if languages.get_or_default(code).require_tr else ""
            v = _voc(code, w, snd)
            if v:
                vocs.append(v)
        lc = (line.get("chunks") or [{}] * len(spans))[j] if j < len(line.get("chunks") or ()) else {}
        en = " ".join(parts)
        en_from = "composed"
        if translation:
            got = _span_en(gloss, words, mine, spans, j, translation, tspans, tw)
            if got:
                en, en_from = got, "span"
        # the chunk's own punctuation at its end, as an LLM's `en` keeps it
        tail = re.search(r"[.!?:;،؟؛…»”\"]+$", sentence[s:e].strip())
        if tail and en:
            en += tail.group(0).replace("،", ",").replace("؟", "?").replace("؛", ";").replace("»", "”")
        weak = all(words[i]["evidence"]["weak"] for i in mine) if mine else True
        out.append({"tr": lc.get("tr") or "", "kana": lc.get("kana") or "", "en": en, "voc": "; ".join(vocs),
                    "evidence": {"v": EVIDENCE_V, "rules": RULES, "level": level, "words": mine,
                                 "en": {"from": en_from, "agree": sum(1 for i in mine
                                                                         if not words[i]["evidence"]["weak"])},
                                 "tr": {"how": lc.get("sure") or ""}, "weak": weak}})
    for w in words:
        w["unit"] = {k: v for k, v in w["unit"].items() if k != "_links"}
    return {"words": words, "chunks": out, "level": level, "translation": translation}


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
        glosstranslate.translate(code, gloss, [_bare(code, u["sentence"])[0] for u in units
                                               if any(c["todo"] for c in u["chunks"])], cancel=cancel)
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
                    if f == "tr" and not L.require_tr and not g["tr"]:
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
            w["sound"] = _head_sound(code, w["lemma"])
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
