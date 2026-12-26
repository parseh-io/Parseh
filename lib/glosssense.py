#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Does a span of the translation say what the chunk's words mean?  (a0.8.7, the order lane's second remit)

A span is the piece of the sentence's machine translation that answers a chunk.  The translator may have chosen a
meaning the dictionary never gives the chunk's word: tr 89 «Sofada» "on the couch", where sofa is a hall.  This
module holds the check, apart from glossing.py; glossing calls it where it accepts a span (`_span_accept`).

    check(gloss, words, mine, span_words, links) -> ("keep",) | ("replace", k, text) | ("refuse", reason)

`span_words`: the span's English words as the translation spells them; `links`: {position in the span: the indexes
of the chunk's words that claim it} (glossing's `claimed`, cut to the span).  A content unit (noun, verb,
adjective, adverb; never a grammar word, a name, or a unit with no sense) whose linked word of the span matches
none of its senses by English lemma is CONTRADICTED.  Variant R says the unit's best sense in that word's place,
inflected as it was; variant F refuses the span (the chunk falls to the writer or the composer).

Every switch is OFF until the A/B says otherwise.  English glosses only: another gloss language keeps every span.
Standard library and Parseh's own getsyn (the English stemmer; WordNet's first-sense synonyms where they are on disk).
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import followfile                   # noqa: E402

SENSE_CHECK = False         # the check itself; off: every span is kept, as before
SENSE_ACTION = "F"          # what follows a contradiction: "R" the word replaced by the best sense, "F" the span refused
SENSE_SYNONYMS = False      # a span word that is a WordNet first-sense synonym of a sense's head agrees too
#                             (mt/synonyms.en.json, as getsyn fetches it; without the file: no synonyms)

CONTENT_UPOS = {"NOUN", "VERB", "ADJ", "ADV"}
_LEADS = {"to", "a", "an", "the", "be", "become", "get", "one's", "oneself", "someone", "something", "sb", "sth"}
_SYN = followfile.Following()        # made from mt/synonyms.en.json: follows the file


SENSE_LY = True             # an adverb in -ly agrees with an adjective sense (angrily: angry); derivation, not inflection
_INFLECTION = re.compile(r"\b(?:plural|past|participle|third-person|gerund|comparative|superlative)\b")
_HEADS = followfile.Following()      # made from English's dictionary: follows the file


def _stem(word):
    import getsyn
    return getsyn.stem(word)


def _en_conn():
    import lookup
    return lookup._conn("en")


def _en_heads(word):
    """The English headwords `word` is an inflection of, by English's own dictionary on this computer (was: be,
    hypotheses: hypothesis); none where it is not here."""
    w = word.casefold()
    import lookup
    _HEADS.fresh(lookup.path_for("en"))
    if w not in _HEADS:
        out = set()
        try:
            c = _en_conn()
            if c is not None:
                for h, note in c.execute("SELECT DISTINCT e.headword, f.note FROM form f JOIN entry e ON "
                                         "e.id = f.entry_id WHERE f.form = ? LIMIT 40", (w,)):
                    if _INFLECTION.search(note or "") and not re.search(r"spelling|abbreviation|obsolete|archaic|"
                                                                        r"misspelling|dialectal|nonstandard", note):
                        out.add(h.casefold())
        except Exception:               # noqa: BLE001  no English dictionary: the stem alone
            pass
        _HEADS[w] = out
    return _HEADS[w]


def lemmas(word):
    """The keys an English word of the span is matched by: its stem and its dictionary headwords' stems."""
    w = re.sub(r"^[^\w']+|[^\w']+$", "", word.casefold())
    out = {_stem(w)} | {_stem(h) for h in _en_heads(w)}
    if SENSE_LY and len(w) > 4 and w.endswith("ly"):
        base = w[:-1] + "e" if w.endswith("bly") else (w[:-4] if w.endswith("ically") else
                                                         (w[:-3] + "y" if w.endswith("ily") else w[:-2]))
        out.add(_stem(base))
    return out


def _syn(stem):
    try:
        import getsyn
        _SYN.fresh(os.path.join(getsyn.MT_DIR, "synonyms.en.json"))
    except Exception:                   # noqa: BLE001  no table: no synonyms
        pass
    if "t" not in _SYN:
        table = {}
        try:
            import getsyn
            p = os.path.join(getsyn.MT_DIR, "synonyms.en.json")
            if os.path.isfile(p):
                with open(p, encoding="utf-8") as fh:
                    table = getsyn.keyed_now(json.load(fh))
        except Exception:               # noqa: BLE001  no table: no synonyms
            table = {}
        _SYN["t"] = table
    return set(_SYN["t"].get(stem) or ())


def senses(w):
    """The unit's English senses in rank order: what it was given, then its alternatives (glossing's `alts`)."""
    out = []
    for s in [w.get("equivalent") or ""] + [a.get("equivalent") or "" for a in w.get("alts") or ()]:
        s = re.sub(r"\([^)]*\)", " ", s).strip()
        if s and s not in out:
            out.append(s)
    return out


def head(sense):
    """A sense's head word: a verb's ("to look at": look), else its last word ("stone monument": monument)."""
    ws = re.findall(r"[^\W\d_][\w'-]*", sense.casefold())
    if not ws:
        return ""
    if ws[0] == "to" and len(ws) > 1:
        rest = [x for x in ws[1:] if x not in _LEADS]
        return rest[0] if rest else ws[1]
    rest = [x for x in ws if x not in _LEADS]
    return (rest or ws)[-1]


SENSE_DOUBT = True          # never contradicted where the lemma is in doubt: the look-up's first lemma for the word
#                             is another (derdi: demek, the analyzer's dert), or the look-up finds none (فضحك)
SENSE_DOUBT_NONE = True     # ... where the look-up finds nothing (فضحك); off for a language whose look-up is not its
#                             form table (Persian's is empty: مشنگ, خانواده‌های), where nothing would be read
SENSE_DOUBT_WEAK = False    # ... or the unit is marked weak (unsure): measured both ways


def _first_lemma(code, surface):
    """The look-up's first lemma for a surface form: the form itself where it is a headword (banca), else the form
    table's first row (derdi: demek); None where it finds nothing; "" where there is no dictionary."""
    try:
        import lookup
        c = lookup._conn(code)
        if c is None:
            return None
        w = surface.casefold()
        if c.execute("SELECT 1 FROM entry WHERE headword = ? LIMIT 1", (surface,)).fetchone():
            return surface
        row = c.execute("SELECT e.headword FROM form f JOIN entry e ON e.id = f.entry_id WHERE f.form = ? LIMIT 1",
                        (w,)).fetchone()
        return row[0] if row else None
    except Exception:                   # noqa: BLE001  no dictionary: no doubt raised
        return ""


def in_doubt(code, w):
    """Is the unit's lemma in doubt, so that no span may be refused over it?"""
    if not SENSE_DOUBT or not code:
        return False
    if SENSE_DOUBT_WEAK and (w.get("weak") or (w.get("evidence") or {}).get("weak")):
        return True
    u = w.get("unit") or {}
    surface = w.get("w") or u.get("phrase") or " ".join(u.get("words") or ()) or ""
    if not surface:
        return False
    first = _first_lemma(code, surface)
    if first is None:
        return SENSE_DOUBT_NONE
    return bool(first) and first.casefold() != (w.get("lemma") or "").casefold()


def content_unit(w):
    """A unit the check reads: a noun, verb, adjective or adverb with a sense; never a grammar word or a name."""
    if (w.get("unit") or {}).get("kind") in ("grammar", "name") or w.get("marker") not in (None, "") or \
            w.get("absorbed") is not None or w.get("aux"):
        return False
    if (w.get("evidence") or {}).get("chose") == "name" or w.get("named"):
        return False
    return w.get("upos") in CONTENT_UPOS and bool(senses(w))


def agrees(sense_list, word, synonyms=None):
    """Does an English word of the span say one of the senses, by lemma (inflections; a sense of several words by
    its head; synonyms where asked and on disk)?"""
    synonyms = SENSE_SYNONYMS if synonyms is None else synonyms
    ks = lemmas(word)
    heads = {_stem(head(x)) for x in sense_list if head(x)}
    whole = {_stem(x) for x in sense_list if " " not in x.strip()}
    if ks & (heads | whole):
        return True
    return bool(synonyms and any(_syn(k) & heads for k in ks))


def verdict(gloss, w, linked_words, synonyms=None):
    """"agrees", "contradicted", or None (not read: another gloss language, not a content unit, nothing linked)."""
    if gloss != "en" or not content_unit(w) or not linked_words:
        return None
    sl = senses(w)
    return "agrees" if any(agrees(sl, x, synonyms) for x in linked_words) else "contradicted"


def inflect(base, like):
    """`base` said as `like` was: plural, past, -ing (the regular endings only; an irregular form is not guessed)."""
    b, l = base.casefold(), re.sub(r"[^\w']+$", "", like.casefold())
    if " " in b:
        return None
    if l.endswith("ing") and not b.endswith("ing"):
        return (b[:-1] if b.endswith("e") else b) + "ing"
    if l.endswith("ed") and not b.endswith("ed"):
        return b + ("d" if b.endswith("e") else "ed")
    if l.endswith("s") and not l.endswith("ss") and not b.endswith("s"):
        return b + ("es" if re.search(r"(sh|ch|x|z)$", b) else "s")
    if _stem(l) != l and _stem(l) != b:
        return None                     # an irregular form (went, children): not guessed
    return b


def check(gloss, words, mine, span_words, links, action=None, synonyms=None, code=None):
    """The span's verdict for chunk `mine`: ("keep",), ("replace", k, text) for the span's word k, or
    ("refuse", reason).  Off (SENSE_CHECK), and for a gloss other than English: always ("keep",)."""
    if not SENSE_CHECK or gloss != "en":
        return ("keep",)
    action = action or SENSE_ACTION
    for i in mine:
        w = words[i]
        if in_doubt(code, w):
            continue                    # tr 90 derdi: the analyzer's dert, the look-up's demek
        ks = sorted(k for k, who in links.items() if i in who)
        v = verdict(gloss, w, [span_words[k] for k in ks], synonyms)
        if v != "contradicted":
            continue
        if action == "R" and len(ks) == 1:
            best = head(senses(w)[0]) if " " in senses(w)[0] and not senses(w)[0].startswith("to ") else \
                re.sub(r"^to\s+", "", senses(w)[0])
            said = inflect(best, span_words[ks[0]]) if " " not in best else best
            if said:
                tail = re.search(r"[^\w']+$", span_words[ks[0]])
                lead = span_words[ks[0]][:1].isupper()
                said = (said[:1].upper() + said[1:]) if lead else said
                return ("replace", ks[0], said + (tail.group(0) if tail else ""))
        return ("refuse", "a word the dictionary never gives %s" % (w.get("lemma") or "the chunk's word"))
    return ("keep",)
