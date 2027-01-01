#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT A PRACTICE PACK OR A DICTIONARY WAS MADE WITH, part by part, so that "older" says itself (docs/words.md "What a
pack was made with").

A pack is made from sentences and a dictionary, whose dates it keeps, and by Parseh's own rules: how a word is looked up,
the spoken tables, the sounds, the sentences never used.  Those are files of Parseh that people improve, and whoever
changed one had to remember to raise a number (wordpack.PACK_RULES, getdict.DICT_RULES).  Here each part is a short digest
of what its files SAY for the pair's language, written into the pack's or dictionary's meta (`made_of`) when it is built;
`changed` compares them with what is here now and names the parts that moved.

- What counts is the data (lib/langstamp.py): a note, a key that begins with "_", the order of the keys change nothing.
- A language's own files only: an edit for Turkish leaves the Hindi packs alone.  A variety has its language's too.
- A builder's rules are its constants (RULE_THIS = True, KEEP_PER_SENSE = 12): a rule is added as a switch and tuned as a
  number in this code.  A change that is neither still raises PACK_RULES or DICT_RULES by hand.
- A pack or dictionary WITHOUT the stamp, or without a part in it, says nothing of it: nothing is called behind for having
  been made before the stamp existed.
- Only where it was made.  A pack that came from another computer may be older or newer than this Parseh: the digests
  differ either way, and its own computer says it (wordjobs.pack_state)."""
import hashlib
import json
import os
import re

import langstamp

KEY = "made_of"
# a part -> the files of lib/lang it is made of, by their ends, and its name in the learner's words
PACK_FILES = {
    "lookup": ("lookup.json", "verbs.json", "words.json", "simplified.json", "unihan.json"),
    "spoken": ("spoken.words.tsv", "spoken.verbs.tsv", "spoken.say.json"),
    "sounds": ("ipa.json", "romaji.json"),
    "grammar": ("chunk.json", "grammar.json", "gloss.json"),
}
DICT_FILES = {"sounds": ("ipa.json", "romaji.json")}
NAMES = {
    "lookup": "the rules words are looked up by", "spoken": "the tables of everyday speech",
    "sounds": "the pronunciation rules", "grammar": "the list of grammar words",
    "letters": "the spelling rules", "blocked": "the list of sentences never used",
    "concepts": "the list of first meanings", "rules": "the rules a practice pack is made by",
    "rules_written": "the rules written entries are used by", "rules_spoken": "the rules everyday speech is read by",
    "recipe": "the way its source is read",
}
# compared only where both have them: a file that came or went is said by itself (wordjobs._written_behind, "spoken")
GATED = ("rules_written", "rules_spoken")
CONCEPTS = os.path.join(langstamp.LANG_DIR, "en.concepts.json")
# the capitals of a builder that change nothing in what it writes: places, memory, what is said, the count of its last build
# (RULE_COUNTS), and the numbers that are compared by themselves (the rules' own, the format's)
_NOT_RULES = re.compile(r"HERE$|ROOT$|.*_(?:DIR|FILE)$|SCHEMA$|PACK_(?:FORMAT|RULES)$|RULES_|CHECK_|TRACE$|STEPS$|"
                        r"ALIGN_MIN_FREE_MB$|TOKEN_MEMO$|TATOEBA_LICENCE$|RULE_COUNTS$")


def _sha(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12] if text else ""


def _lang_files(code, ends):
    """The files of lib/lang for `code` with these ends: the language's own, then the variety's (ar.egy)."""
    base = code.split(".")[0]
    return [os.path.join(langstamp.LANG_DIR, "%s.%s" % (k, e)) for k in dict.fromkeys((base, code)) for e in ends]


_KEPT = {}


def _files(code, paths):
    """One digest of what these files say for the language; "" where there are none.  Kept while the files stand as they
    are: a pair's page asks at every look, and Chinese's tables of characters are long."""
    base = code.split(".")[0]
    at = (base, tuple((p, langstamp._stat(p)) for p in paths))
    if at not in _KEPT:
        got = [(os.path.basename(p), langstamp.says(p, base)) for p in paths]
        _KEPT[at] = _sha("\0".join("%s\0%s" % g for g in got if g[1]))
    return _KEPT[at]


def _plain(v):
    """A constant's value as text, the same on every computer; None for what is no plain value (a function)."""
    if isinstance(v, (bool, int, float, str, type(None))):
        return repr(v)
    if isinstance(v, re.Pattern):
        return "re:%r" % v.pattern
    if isinstance(v, dict):
        items = [(_plain(k), _plain(x)) for k, x in v.items()]
        return None if any(None in i for i in items) else "{%s}" % ",".join(sorted("%s:%s" % i for i in items))
    if isinstance(v, (tuple, list, set, frozenset)):
        items = [_plain(x) for x in v]
        if None in items:
            return None
        return "(%s)" % ",".join(sorted(items) if isinstance(v, (set, frozenset)) else items)
    return None


def constants(*modules, only="", without=()):
    """One digest of the modules' rules: their constants (NAMES_IN_CAPITALS) and what they are set to; `only` those with
    this word in their name, or all but those with a word of `without`."""
    out = []
    for m in modules:
        for k in sorted(vars(m)):
            words = set(k.split("_"))
            if re.match(r"[A-Z][A-Z0-9_]*$", k) and not _NOT_RULES.match(k) and (not only or only in words) \
                    and not words & set(without):
                v = _plain(getattr(m, k))
                if v is not None:
                    out.append("%s.%s=%s" % (m.__name__, k, v))
    return _sha("\n".join(out))


def pack(code, gloss="en"):
    """{part: digest} of a practice pack of `code` glossed in `gloss` made now.  A rule that cannot change it does not count
    (wordpack.RULES_GATED says the same of the numbers): the written entries' where the pair has none, everyday speech's
    where the language has no tables of it -- parts of their own, "" there (GATED)."""
    import wordpack
    import wordsense
    import writtensource
    out = {part: _files(code, _lang_files(code, ends)) for part, ends in PACK_FILES.items()}
    out["letters"] = _files(code, [langstamp.LETTERS])
    out["concepts"] = _files("en", [CONCEPTS])
    out["blocked"] = _sha("\n".join(sorted(wordpack.blocked_sentences(code.split(".")[0]))))
    mods = (wordpack, wordsense)
    out["rules"] = constants(*mods, without=("WRITTEN", "SPOKEN"))
    out["rules_written"] = constants(*mods, only="WRITTEN") if writtensource.path_for(code.split(".")[0], gloss) else ""
    out["rules_spoken"] = constants(*mods, only="SPOKEN") if out["spoken"] else ""
    return out


def dictionary(code):
    """{part: digest} of the dictionary getdict makes of Wiktionary for `code` now."""
    out = {part: _files(code, _lang_files(code, ends)) for part, ends in DICT_FILES.items()}
    out["letters"] = _files(code, [langstamp.LETTERS])
    return out


def own(code, recipe=""):
    """{part: digest} of a dictionary of the language's own (lib/owndict.py), read by `recipe`, a file of lib/lang."""
    return {"recipe": _files(code, [os.path.join(langstamp.LANG_DIR, recipe)]) if recipe else ""}


def changed(stamp, now):
    """The parts (their keys) a stamp written at a build names that say something else now, in NAMES' order.  `stamp` as
    the meta holds it: JSON text, or nothing."""
    try:
        was = json.loads(stamp or "{}")
    except (TypeError, ValueError):
        return []
    if not isinstance(was, dict):
        return []
    return [p for p in NAMES if p in was and p in now and was[p] != now[p]
            and (p not in GATED or was[p] and now[p])]


def why(parts, language):
    """Why a pack is behind, in the learner's words: "the pronunciation rules and the list of grammar words changed in
    Parseh after the pack was built (Persian)"."""
    names = [NAMES[p] for p in parts]
    said = names[0] if len(names) == 1 else "%s and %s" % (", ".join(names[:-1]), names[-1])
    return "%s changed in Parseh after the pack was built (%s)" % (said, language)
