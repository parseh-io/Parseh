# SPDX-License-Identifier: GPL-3.0-or-later
"""THE LEARNER'S DICTIONARY READ BACKWARDS, for English as the text: the heads of the learner language's own
dictionary (dict/<gloss>.db, Wiktionary through kaikki, whose senses are English) whose English gloss IS the English
lemma -- a whole sense line or a whole item of one (split at ; and ,, "to " taken off a verb's), never a word inside
a definition; the part of speech agreeing where both sides give one.

en-fa group B (TODOs/a0.8.7-eval/en-fa): in 12 of 16 wrong senses the translation's right word was no meaning of the
head at all -- en.db gave Persian only through a later, one-word sense (jerk: "To masturbate."), while fa.db has
تکان for "jerk", جلب کردن for "to attract", گیج for "confused".

GUARDED: such a head is never a meaning by itself.  glossuses.better offers it only where the translation uses it
(so it can only replace a meaning the translation does not use by one it does).  A language with no dictionary
installed gives nothing.
"""
import functools
import re

# the switch: the learner languages it serves, as two blind readers found it (12-24, with the part-of-speech mend):
# fa 19/1, 19/0; tr 11/2, 11/2; es 18/8, 19/5 in at two to one or better; fr 10/5, 8/5 (18 to 10) out until 30 more
# replaced chunks read at two to one; de 8/6, 8/5 out (doctor -> Ärztin, sich, pool); empty, `candidates` gives nothing
BACKWARDS = frozenset(("fa", "tr", "es"))

ITEM_WORDS = 3                  # an item of at most this many words is a gloss; a longer one is a definition
_PAREN = re.compile(r"\([^()]*\)|\[[^\[\]]*\]|\{[^{}]*\}")
_POS = {"VERB": {"verb"}, "AUX": {"verb"}, "NOUN": {"noun"}, "PROPN": {"name", "noun"}, "ADJ": {"adj"},
        "ADV": {"adv"}, "ADP": {"prep", "postp"}, "PRON": {"pron"}, "DET": {"det", "article"}, "NUM": {"num"},
        "INTJ": {"intj"}, "CCONJ": {"conj"}, "SCONJ": {"conj"}}
_PARTICIPLE_ALSO = {"adj"}      # "confused", "exposed": a participle is glossed by an adjective as well


def _conn(gloss):
    import lookup
    try:
        return lookup._conn(gloss)
    except Exception:           # noqa: BLE001  no dictionary
        return None


def _items(line):
    """A sense line's whole glosses: the line, then its items (at ; and ,), "to " off; marks and notes off."""
    line = _PAREN.sub(" ", line or "")
    out = []
    for part in re.split(r"[;,]", line):
        t = " ".join(part.split()).strip(" .:!?\"'").casefold()
        if t.startswith("to "):
            t = t[3:]
        if t and len(t.split()) <= ITEM_WORDS and t not in out:
            out.append(t)
    return out


def index(gloss):
    """{English gloss: [(head, pos, entry id, line, tags)]} for the learner language, {} without its dictionary.
    Kept by the dictionary file's stamp, as lookup._conn keeps its connection: a dictionary got again from Settings
    while the server runs is read again (tests-py, 12-25)."""
    try:
        import lookup
        stamp = lookup._stamp(lookup.path_for(gloss))
    except Exception:           # noqa: BLE001  an unknown language: no file to watch
        stamp = None
    return _index(gloss, stamp)


@functools.lru_cache(maxsize=16)
def _index(gloss, stamp):
    c = _conn(gloss)
    if c is None:
        return {}
    out = {}
    try:
        rows = c.execute("SELECT id, headword, pos, sense, sense_tags FROM entry").fetchall()
    except Exception:           # noqa: BLE001  a dictionary of another shape
        return {}
    for eid, head, pos, sense, tags in rows:
        tag_lines = (tags or "").split("\n")
        for i, line in enumerate((sense or "").split("\n")):
            for item in _items(line):
                out.setdefault(item, []).append((head, (pos or "").casefold(), eid, i,
                                                 tag_lines[i] if i < len(tag_lines) else ""))
    return out


index.cache_clear = _index.cache_clear


def candidates(gloss, lemma, upos=None, feats=None):
    """The learner language's heads whose English gloss is `lemma` -> [{head, pos, ref, tags}], dictionary order, one
    per head.  `upos` (the parse's): only heads of an agreeing part of speech (a participle also an adjective)."""
    gloss = (gloss or "").split(".")[0]
    if not lemma or (gloss not in BACKWARDS if not isinstance(BACKWARDS, bool) else not BACKWARDS):
        return []
    want = set(_POS.get(upos or "", ()))
    if want and upos == "VERB" and (feats or {}).get("VerbForm") == "Part":
        want |= _PARTICIPLE_ALSO
    out, seen = [], set()
    for head, pos, eid, line, tags in index(gloss).get(lemma.casefold().strip(), ()):
        if want and pos and pos not in want:
            continue
        if head in seen:
            continue
        seen.add(head)
        out.append({"head": head, "pos": pos, "ref": "back:%s:%s:%d" % (gloss, eid, line), "tags": tags})
    return out
