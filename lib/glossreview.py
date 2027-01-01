# SPDX-License-Identifier: GPL-3.0-or-later
"""THE REVIEW OF PARSEH'S GLOSSES BY AN AI ASSISTANT (a0.8.7, its levels a0.8.8; the owner, 2026-12-24/25: "the LLM review skill is
super simple to implement and extremely important for the functionality of this update"; docs/glossing.md "The
review by an AI assistant").

    glossreview.select(surface, where, share=None, count=None, part=None, level=None) -> {"chunks", "glossed", ...}
    glossreview.offer(surface, where, share=None, count=None, part=None) -> [each level: how many passages, about how
                                                                            many tokens]
    glossreview.prepare(surface, where, share=None, count=None, replace=False, part=None, level=None) -> {"folder", ...}
    glossreview.take(surface, where) -> {"changed": [...], "kept": [...], "dropped": [...]}
    glossreview.take_back(surface, where, n) -> {"ok", "line"}
    glossreview.state(surface, where) -> {"folder", "asked", "waiting", "applied": [...]}
    glossreview.held(surface, where, glossed, before)   # an engine re-gloss keeps a reviewed chunk as it stands

`surface` is "book" (where: the book's folder), "video" (the video's folder), "text" (where: "<folder>/<id>" of a
text on the Texts shelf) or "entry" (where: "<code>/<gloss>/<entry id>", a dictionary entry at the Dictionary door,
its texts glossed into the same sentence store under the source "dictionary:<entry id>"; a0.8.7) or "deck" (where: a
pair's name, "hi-en": the meanings a practice pack is least sure of; a0.8.11, lib/wordreview.py).  ONE MECHANISM: each is read as units (a sentence or a caption) of chunks,
each chunk with its fields and its stored record (glossing.json's chunks for a book or a video; the sentence store's
chunk for a text), and everything below works on that.

THREE LEVELS (a0.8.8, the owner 2026-12-28: "it should be possible to correct to multiple levels of aggressiveness"),
chosen before the folder is made; the assistant is told what each asks (lib/skills.py parseh-review, REVIEW.md):
  "doubted"  what the page marks (glossdoubt.reasons: the check refused the translation's words, they name none of the
             chunk's words, the translations do not say it, the weakest fifth ...); only a WRONG gloss is corrected;
  "odd"      those, and every chunk with a smaller sign the record holds (SAY_MORE, and the old line's kinds the page
             does not mark); a gloss that is only USABLE is improved too;
  "all"      every chunk Parseh glossed and nobody has written over since, in the text's order; each is made RIGHT.
No level given is "doubted".  At the first two the chunks are ranked by the reasons' weight and then the weakest share
first, within a budget (a share of the glossed chunks, or a count); "all" has no budget but a part.  COUNT_MOST chunks
at most in one folder, at every level: the rest is offered once these are taken in.

THE REVIEWED MARK KEEPS THE LEVEL (`reviewed.level`; none: "doubted", the only one a0.8.7 had).  A chunk KEPT is offered
again at a higher level, never at the same or a lower one; a chunk CHANGED is the assistant's line, not Parseh's, and is
offered no more, as a person's is not.

A PART (a0.8.7, the owner 2026-12-26: "focus on part of the book instead of reviewing it all"): `part` is
{"first", "last", "said"?}, the stretch "gloss a stretch" takes -- a book's chunks and a video's captions as
glossjob numbers them, a text's sentences counted from 0 -- and everything is counted INSIDE it: the chunks glossed,
the doubtful, the budget's share, the tokens.  None: the whole text.  The folder is one per text: while a review of
one part is asked and not all taken in, another part is refused, in words (take its answers in, or remove the folder,
first); REVIEW.md says which part was asked.

THE FOLDER Parseh hands over (Parseh never launches the agent: the a0.4.2 rule): REVIEW.md (what to do, the pair, the
text's names), chunks.jsonl (one compact line per chunk asked), answers.jsonl (empty: the agent's), skill/SKILL.md
(the parseh-review skill, so an agent with nothing installed has it).  Parseh's own copy of what it asked is kept
OUTSIDE the folder (state.json beside it), so an answer is held to that and never to what the folder says now.

THE WAY BACK: each answer line is held to what was asked (the id, the chunk's text, its gloss as it was when asked:
a chunk edited since is left alone), its fields to their shape; then it is written through the door the parseh-gloss
answer takes (glossregion.book_apply / video_apply, a re-gloss of its one sentence confirmed, every other chunk given
as it stands, so only the fields the answer changed land, through the surface's own checks), or into the text's
sentence record.  Every chunk answered carries the reviewed mark (glossing.reviewed: "changed" or "kept"), and every
change is listed with what it replaced, to be taken back one by one.

A DICTIONARY MARKED "derive": false (owndict.whole_only: the Chinese Ministry's) is never cut, reworded or translated
here: its entries go into the folder whole, with their credit, or not at all.
"""
import hashlib
import json
import os
import re
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for _p in (HERE, os.path.join(ROOT, "youtube", "lib")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import glossing                                                 # noqa: E402
import glossjob                                                 # noqa: E402
import languages                                                # noqa: E402

STORE = os.path.join(ROOT, "review")        # review/<name>/{state.json, folder/}: a harness points it at its own tree
STATE_V = 1
FIELDS = ("kana", "tr", "voc", "en")
SURFACES = ("book", "video", "text", "entry", "deck")
STORED = ("text", "entry")                  # the surfaces whose chunks live in the sentence store (lib/texts.py)
NAMED = STORED + ("deck",)                  # those whose `where` is a name, not a folder (the deck's: lib/wordreview.py)
BY = "an AI assistant"                      # the reviewed mark's `by`
SHARE_DEFAULT = 0.10                        # a tenth of the glossed chunks, at most the doubtful ones
COUNT_MOST = 400                            # never more chunks than this in one folder
FIELD_MOST = 400                            # characters a field of an answer may hold
# TOKENS: what an agent reads.  The skill and REVIEW.md once, then each chunk's line, from their UTF-8 bytes.  2.2 since
# a0.8.8: ten folders read whole by a Claude Opus 5.6 at low effort (2026-12-28) took 2.1 bytes a token in German,
# Italian and Catalan and 2.4 in Persian, where 3.0 said a third too few.  Another model counts otherwise: "about"
BYTES_PER_TOKEN = 2.2
BYTES_PER_TOKEN_EN = 2.9                    # the skill and REVIEW.md, English
# and what it writes: about 105 tokens a passage, and 800 beside (12 folders of 8 to 60 passages, the same day)
WRITTEN_ONCE, WRITTEN_PER = 800, 105
FIXED_TOKENS_MEASURED = None                # set from the run when it is measured; None: counted from the files
CLASSES = ("choice", "dictionary", "missing", "free", "cut", "grammar", "name", "voc", "clumsy", "other")
SAMPLE = 48                                 # a level's tokens are counted from this many of its lines, and scaled

# THE LEVELS, lowest first: the name and the sentence the dialog shows, and what the request's `level:` says
LEVELS = ("doubted", "odd", "all")
LEVEL_NAME = {"doubted": "Only what Parseh doubted", "odd": "Also what looks odd", "all": "Everything"}
LEVEL_SAY = {
    "doubted": "The glosses marked with dots. The assistant corrects one only where it is wrong.",
    "odd": "Those, and the ones with a smaller sign of trouble. The assistant corrects what is wrong, and also improves "
           "a gloss that gives the meaning but is clumsy, too literal or a near word.",
    "all": "Every gloss Parseh wrote here. The assistant reads each one and makes it right.",
}
CHANGED = len(LEVELS)                       # the standing of a chunk a review changed: above every level

# THE REASONS, in plain words, and their weight in the ranking
SAY_MORE = {
    "disagree": "the two translations give it different words",
    "cut": "a word group is cut across chunks here",
    "own": "its line comes from the dictionary alone, no translation gave it",
    "written": "a meaning comes from Parseh's written entries, not from a dictionary",
    "composed": "its line is put together from its words' meanings, one by one",
    "fellback": "the translation could not be divided among the chunks here",
    "little": "its words' meanings were chosen on little evidence",
    "guessed": "which of its words go together was only guessed",
    "between": "the glosses of this sentence leave out, or say twice, a word of its translation",
}
# "phrase" is above all the others together, by more than 1: a compound verb read as a phrase is read first
WEIGHT = {"phrase": 40.0, "refuse": 4.0, "silent": 3.0, "unexpressed": 3.0, "weak": 2.0, "disagree": 1.5, "cut": 1.0, "own": 1.0,
          "written": 0.5, "composed": 1.5, "fellback": 1.0, "little": 1.0, "guessed": 0.8, "between": 0.8,
          "left": 4.0, "refused": 3.0, "unfound": 3.0, "thin": 1.0}
# A SIGN THAT FIRES ON MOST OF A TEXT SEPARATES NOTHING IN IT.  Which one does depends on how the text was glossed, not on
# the language: "composed" was on 41 to 72 % of five short texts glossed from the dictionaries alone and on 0 to 3 % where a
# translator worked, "disagree" on 58 % of a book with two translators (2026-12-28, docs/glossing.md).  So it is
# counted in each text: a smaller sign on more than SIGN_MOST of its glosses brings none in by itself, and weighs nothing
SIGN_MOST = 0.5
SIGN_LEAST = 10                             # fewer glosses than this: every sign counts


class Refused(ValueError):
    """What cannot be done, in words worth showing."""


WHOLE = "this dictionary's entries are given whole, with their credit: they are not reviewed"


# ------------------------------------------------------------------------------------------- reading the text
def _text_where(where):
    folder, _s, tid = str(where or "").partition("/")
    return folder, tid


def _entry_where(where):
    code, _s, rest = str(where or "").partition("/")
    gloss, _s, eid = rest.partition("/")
    return code, gloss, eid


def _entry_said(where):
    """A dictionary entry as it is reviewed -> (code, gloss, its dictionary, its headword, [sentence, ...]): its texts in
    its headword's language, as the sentence store holds them (lib/dictdoor.py: what its Gloss with Parseh glossed).  A
    dictionary marked "derive": false is never reviewed."""
    import dictdoor
    import owndict
    code, gloss, eid = _entry_where(where)
    if eid.startswith(SENT):            # a device's entry (sent_entry): its sentences, sent with the job
        st = _load(os.path.join(STORE, _sent_name(eid), "state.json")) or {}
        if not st.get("lent"):
            raise Refused("no such entry")
        return code, gloss, st.get("source") or "", st.get("word") or "", list(st["lent"])
    e = dictdoor.any_entry(code, eid) if code and gloss and eid else None
    if e is None:
        raise Refused("no such entry")
    src = eid.partition(":")[0]
    if owndict.whole_only(src):
        raise Refused(WHOLE)
    # the texts written in the headword's language (a bilingual dictionary's English definitions are not this
    # surface's: they are glossed, where a reader asks, as English)
    lang = dictdoor.base_code(code)
    out = [x for t in dictdoor._work(e, code, gloss) if t["lang"] == lang for x in dictdoor._shown(t["text"], t["lang"], gloss)]
    return code, gloss, src, e.get("headword") or "", list(dict.fromkeys(out))


def _entry_sentences(where):
    """-> (code, gloss, [sentence, ...]) of _entry_said."""
    code, gloss, _src, _word, ss = _entry_said(where)
    return code, gloss, ss


def language(surface, where):
    """-> (code, gloss, variety)."""
    if surface == "deck":
        import wordreview
        return wordreview.language(where)
    if surface == "entry":
        code, gloss, _eid = _entry_where(where)
        return code, gloss, None
    if surface == "text":
        import texts
        t = texts.read_text(*_text_where(where))
        if t is None:
            raise Refused("no such text")
        return t["code"], t["gloss"], t.get("variety")
    return glossjob.language_of(surface, where)


def entry_sentences(where):
    """An entry's sentences as they are reviewed, for a device that sends its review to a computer; Refused for a
    dictionary that is never reviewed."""
    return _entry_sentences(where)[2]


def entry_headword(where):
    """An entry's word, for the job that sends its review: with its sentences, what tells the computer which entry it is."""
    return _entry_said(where)[3]


# WHICH ENTRY A REVIEW IS OF is said by its content -- its dictionary, its headword and its sentences -- and never by
# its id: the id is a row of one dictionary file, and a rebuilt file numbers its rows anew (row 1 is casa in one build
# and informatica in the next, or on another of the person's computers).  So its folder and its changes are filed under
# a name made from the content (_entry_name), the same on every install.
SENT = "sent."                              # "<code>/<gloss>/sent.<name>": an entry a job brought, whatever this copy has


def _entry_name(code, gloss, src, word, sentences):
    slug = re.sub(r"[^A-Za-z0-9_-]+", "-", word or "")[:40].strip("-") or "word"
    return "entry-%s-%s" % (slug, hashlib.sha1(json.dumps([code, gloss, src, word or "", sentences]).encode("utf-8")).hexdigest()[:16])


def _sent_name(eid):
    name = eid[len(SENT):]
    if not re.fullmatch(r"entry-[A-Za-z0-9_-]+", name):       # it comes with a job: never a path
        raise Refused("no such entry")
    return name


def sent_entry(where, headword, sentences):
    """The entry a job from another device is about, the one the SENDER showed, kept with its review (its sentences are
    needed again when the answers are taken in) -> where it is reviewed here.  Where this computer has that very entry,
    under any number, its page finds the same review, since both are filed by the content."""
    import owndict
    code, gloss, eid = _entry_where(where)
    src = eid.partition(":")[0]
    if owndict.whole_only(src):
        raise Refused(WHOLE)
    word = headword if isinstance(headword, str) else ""
    ss = [s for s in sentences if isinstance(s, str) and s][:2000]
    name = _entry_name(code, gloss, src, word, ss)
    p = os.path.join(STORE, name, "state.json")
    _write_json(p, dict(_load(p) or _new_state(), lent=ss, source=src, word=word))
    return "%s/%s/%s%s" % (code, gloss, SENT, name)


def _asked_of(st):
    """The sentences (their names in the store) a review's state asks about or changed."""
    return {str(x.get("addr") or "").split("#")[0] for x in
            list((st.get("asked") or {}).values()) + list(st.get("applied") or ())}


def _entry_home(where):
    """The folder of an entry's review: the one named by its content; where that holds none, one asked about these very
    sentences of this dictionary (the newest) -- a0.8.7 filed a review by the row, and an entry whose text changed in one
    line has another name.  It is read where it is: an assistant may be writing in it.  A folder that asked about
    anything else is another word's: never shown, and in nobody's way."""
    import texts
    code, gloss, src, word, ss = _entry_said(where)
    eid = _entry_where(where)[2]
    own = os.path.join(STORE, _sent_name(eid) if eid.startswith(SENT) else _entry_name(code, gloss, src, word, ss))
    if _asked_of(_load(os.path.join(own, "state.json")) or {}) or not os.path.isdir(STORE):
        return own
    c = texts.code_of(code)
    here = {texts.sentence_hash(c, gloss, s) for s in ss}
    found = []
    for n in os.listdir(STORE):
        st = (_load(os.path.join(STORE, n, "state.json")) if n.startswith("entry-") else None) or {}
        asked = _asked_of(st)
        if not asked or not asked <= here:
            continue
        c_, g_, e_ = _entry_where(st.get("where"))
        if (c_, g_, st.get("source") or e_.partition(":")[0]) == (code, gloss, src) and \
                (not st.get("word") or not word or st["word"] == word):
            found.append((st.get("made") or 0, n))
    return os.path.join(STORE, max(found)[1]) if found else own


def stored_records(surface, where):
    """The glosses of a text's or an entry's sentences as this copy keeps them, for the job that sends its review to a
    computer."""
    import texts
    ss = _entry_sentences(where)[2] if surface == "entry" else \
        [x for _h, x in texts.text_sentences(texts.read_text(*_text_where(where)))]
    code, gloss = _store_of(surface, where)
    return [r for r in (texts.sentence(code, gloss, s) for s in dict.fromkeys(ss)) if r and r.get("chunks")]


def keep_records(surface, where, records):
    """The glosses the job brought (stored_records), kept where this copy has none: sync need not have run first."""
    import texts
    code, gloss = _store_of(surface, where)
    # a text names its sentences itself (texts.sources)
    texts.keep_missing(code, gloss, records, "dictionary:%s" % _entry_where(where)[2] if surface == "entry" else None)


def _part(part):
    """-> (first, last, said) of a part, or None for the whole text; Refused for one that is not a stretch."""
    if part is None:
        return None
    if not isinstance(part, dict):
        raise Refused("a part is a stretch: its first and its last")
    a, b = part.get("first"), part.get("last")
    for v in (a, b):
        if not isinstance(v, int) or isinstance(v, bool) or v < 0:
            raise Refused("a part's first and last are whole numbers")
    if b < a:
        raise Refused("a part ends after it starts")
    said = part.get("said")
    return a, b, (str(said).strip()[:120] if isinstance(said, str) and said.strip() else "")


def units(surface, where, part=None):
    """The text as units: [{"key", "address", "chunks": [{"j", "fa", "vals", "glossable", "n"?}], "sentence"}], and
    the records by chunk address "<key>#<j>" (the stored chunk record: {"fa", "en"?, "evidence": {"en": {...}},
    "words"}), and the names: -> (units, records, names)."""
    p = _part(part)
    if surface == "deck":
        import wordreview
        return wordreview.units(where)      # (a deck has no parts: its words have no order but how common they are)
    if surface == "text":
        return _text_units(where, p)
    if surface == "entry":
        return _entry_units(where, p)
    if surface not in SURFACES:
        raise Refused("no surface %r" % surface)
    import glossland
    first, last = glossjob.whole(surface, where)
    if p:                                   # the stretch, inside the whole
        first, last = max(first, p[0]), min(last, p[1])
        if last < first:
            raise Refused("that part is outside this %s" % surface)
    ctx, us = glossland._units(surface, where, first, last)
    out = []
    for u in us:
        # a part's sentences are whole (the context the assistant reads), but only its own chunks are counted and
        # offered: a book's chunk is inside by its number; a video's caption is a unit of its own
        chunks = [{"j": c["j"], "fa": c["fa"], "vals": dict(c["vals"]), "glossable": c.get("glossable", True),
                   "n": c.get("n"),
                   "inside": not p or surface != "book" or not isinstance(c.get("n"), int) or p[0] <= c["n"] <= p[1]}
                  for c in u["chunks"]]
        out.append({"key": u["key"], "address": {"at": u["at"]} if surface == "book" else
                    {"i": u["i"], "start": u["start"]}, "chunks": chunks,
                    "sentence": ctx["L"].word_sep.join(c["fa"] for c in u["chunks"]), "first": chunks[0].get("n"),
                    "last": chunks[-1].get("n")})
    doc = glossjob.read_record(where)
    names = glossjob._names_current(doc.get("names"))
    return out, dict(doc.get("chunks") or {}), names


def _text_units(where, p=None):
    import texts
    t = texts.read_text(*_text_where(where))
    if t is None:
        raise Refused("no such text")
    return _store_units(texts.code_of(t["code"], t.get("variety")), t["gloss"], _in_part(texts.text_sentences(t), p))


def _in_part(pairs, p):
    """A stored surface's sentences, counted from 0, inside a part (its sentences alone); all of them without one."""
    return [x for k, x in enumerate(pairs) if not p or p[0] <= k <= p[1]]


def _entry_units(where, p=None):
    """An entry's part is a stretch of its sentences as its texts are glossed, counted from 0, as a short text's."""
    import texts
    code, gloss, sentences = _entry_sentences(where)
    c = texts.code_of(code)
    return _store_units(c, gloss, _in_part([(texts.sentence_hash(c, gloss, s), s) for s in sentences], p))


def _store_of(surface, where):
    """The sentence store's pair of a stored surface -> (code as the store keys it, gloss)."""
    import texts
    if surface == "entry":
        code, gloss, _eid = _entry_where(where)
        return texts.code_of(code), gloss
    t = texts.read_text(*_text_where(where))
    return texts.code_of(t["code"], t.get("variety")), t["gloss"]


def _store_units(c, gloss, pairs):
    """Units of sentences the sentence store holds, [(key, sentence)] -> (units, records, names)."""
    import texts
    L = languages.get_or_default(c)
    out, recs = [], {}
    for h, s in pairs:
        rec = texts.sentence(c, gloss, s) or {}
        chunks = []
        by = rec.get("by") or "parseh"
        if by == "llm" and any(_changed_mark(ch.get("reviewed")) for ch in rec.get("chunks") or ()):
            by = "parseh"               # a review wrote one of its chunks: the others are still Parseh's
        for j, ch in enumerate(rec.get("chunks") or ()):
            vals = {f: ch.get(f) or "" for f in FIELDS}
            chunks.append({"j": j, "fa": ch.get("fa") or "", "vals": vals, "glossable": bool((ch.get("fa") or "").strip())})
            en = {}
            if isinstance(ch.get("doubt"), dict):
                en["doubt"] = ch["doubt"]
            if isinstance(ch.get("reviewed"), dict):
                en["reviewed"] = ch["reviewed"]
            signs = ch.get("signs") if isinstance(ch.get("signs"), dict) else {}        # texts._record_of (a0.8.8)
            if signs.get("from"):
                en["from"] = signs["from"]
            recs["%s#%d" % (h, j)] = {"fa": ch.get("fa") or "", "en": vals["en"], "signless": "signs" not in ch,
                                      "evidence": dict({"en": en}, **({"weak": True} if signs.get("weak") else {})),
                                      "words": list(ch.get("words_kept") or ()), "by": by}
        if chunks:
            out.append({"key": h, "address": {"h": h}, "chunks": chunks, "s": s, "translation": rec.get("translation"),
                        "sentence": L.word_sep.join(x["fa"] for x in chunks)})
    return out, recs, {"names": [], "book_names": {}}


def _belongs(rec, ch):
    import glossdoubt
    return glossdoubt.belongs(rec, ch["fa"], ch["vals"].get("en", ""))


def _changed_mark(mark):
    return isinstance(mark, dict) and mark.get("outcome") == "changed"


def levels_of(surface):
    """{level: (its name, its sentence)}, lowest first, of a surface: a deck has no "everything" (lib/wordreview.py)."""
    if surface == "deck":
        import wordreview
        return {k: (wordreview.LEVEL_NAME[k], wordreview.LEVEL_SAY[k]) for k in wordreview.LEVELS}
    return {k: (LEVEL_NAME[k], LEVEL_SAY[k]) for k in LEVELS}


def level_of(level):
    """A level as it was asked, or "doubted" where none was; Refused for one there is not."""
    if level is None or level == "":
        return LEVELS[0]
    if level not in LEVELS:
        raise Refused("no such level of review")
    return level


def _standing(rec):
    """How far a chunk was reviewed: -1 never, else the place in LEVELS of the level it was kept at, CHANGED where a
    review wrote it.  A mark with no level was made when there was one level alone."""
    mark = (((rec or {}).get("evidence") or {}).get("en") or {}).get("reviewed")
    if not isinstance(mark, dict):
        return -1
    if _changed_mark(mark):
        return CHANGED
    return LEVELS.index(mark["level"]) if mark.get("level") in LEVELS else 0


def _own(rec, ch):
    """Parseh itself wrote this chunk's gloss as it stands: not a person, not an assistant.  Known by its line, which the
    record keeps: without it nobody can tell (_lineless)."""
    return bool(rec and "en" in rec and _belongs(rec, ch) and rec.get("by", "parseh") == "parseh"
                and _standing(rec) != CHANGED)


def _lineless(rec, ch):
    """Parseh glossed this chunk before it kept its own line of every gloss (a0.8.8): whether a person wrote over it since
    cannot be told, so no level reads it unless the person says so (`older`)."""
    return bool(rec and "en" not in rec and _belongs(rec, ch) and rec.get("by", "parseh") == "parseh"
                and _standing(rec) != CHANGED and ch.get("glossable", True))


def _vouched(us, recs):
    """The records with each lineless chunk's gloss taken as Parseh's as it stands: the person said so (`older`)."""
    out = dict(recs)
    for u in us:
        for ch in u["chunks"]:
            addr = "%s#%s" % (u["key"], ch["j"])
            if _lineless(recs.get(addr), ch):
                out[addr] = dict(recs[addr], en=ch["vals"].get("en", ""))
    return out


def _reviewed(rec):
    return isinstance((((rec or {}).get("evidence") or {}).get("en") or {}).get("reviewed"), dict)


# ------------------------------------------------------------------------------------------- the selection
def reasons(doubt, cut):
    """[(key, words)]: why the review would read this chunk, from its stored doubt alone; [] where it would not."""
    import glossdoubt
    if not isinstance(doubt, dict):
        return []
    back = {v: k for k, v in glossdoubt.SAY.items()}
    out = [(back[w], w) for w in glossdoubt.reasons(doubt, cut, page=False)]
    if doubt.get("joint") != "whole":
        return out
    share = doubt.get("share") if isinstance(doubt.get("share"), dict) else {}
    ch = share.get("chooser") if isinstance(share.get("chooser"), dict) else {}
    cands = share.get("cands") if isinstance(share.get("cands"), dict) else {}
    texts_ = {_fold(x.get("text") if isinstance(x, dict) else x) for x in cands.values()}
    if (share.get("translators") == "disagree" or ch.get("agreed") is False
            or (len(cands) == 2 and len(texts_) == 2)) and not share.get("unexpressed"):
        out.append(("disagree", SAY_MORE["disagree"]))
    if doubt.get("links"):
        out.append(("cut", SAY_MORE["cut"]))
    if doubt.get("spoke") == "own":
        out.append(("own", SAY_MORE["own"]))
    if doubt.get("written_sense"):
        out.append(("written", SAY_MORE["written"]))
    return out


def signs(rec):
    """[(key, words)]: the smaller signs a record holds beside its doubt's reasons, which only the levels above the
    first read; a chunk whose record keeps no doubt has these alone."""
    ev = (rec or {}).get("evidence") or {}
    en = ev.get("en") if isinstance(ev.get("en"), dict) else {}
    doubt = en.get("doubt") if isinstance(en.get("doubt"), dict) else {}
    share = doubt.get("share") if isinstance(doubt.get("share"), dict) else {}
    out = []
    if doubt.get("spoke") == "composed" or en.get("from") in ("composed", "part"):
        out.append("composed")
    if doubt.get("joint") == "fell back":
        out.append("fellback")
    if ev.get("weak"):
        out.append("little")
    if "guessed" in (doubt.get("certainty") or {}).values():
        out.append("guessed")
    if share.get("orphan") or share.get("doubled"):
        out.append("between")
    return [(k, SAY_MORE[k]) for k in out]


def _keys(rec):
    """Every sign and reason but the weakest fifth's this chunk had when Parseh glossed it; a chunk a review changed has
    them in its mark."""
    en = ((rec or {}).get("evidence") or {}).get("en") or {}
    mark = en.get("reviewed")
    if _changed_mark(mark):
        return set(mark.get("signs") or ())
    return {k for k, _w in reasons(en.get("doubt"), None)} | {k for k, _w in signs(rec)}


def _common(us, recs):
    """The smaller signs that fire on more than SIGN_MOST of the glosses here, the reviewed ones counted, so that a review
    brings no sign back."""
    n, c = 0, {}
    for u in us:
        for ch in u["chunks"]:
            rec = recs.get("%s#%s" % (u["key"], ch["j"]))
            if rec and ch.get("inside", True) and _belongs(rec, ch) and ch["vals"].get("en", "").strip():
                n += 1
                for k in _keys(rec):
                    c[k] = c.get(k, 0) + 1
    return {k for k, x in c.items() if x > SIGN_MOST * n} if n >= SIGN_LEAST else set()


def _fold(s):
    return re.sub(r"\W+", " ", str(s or "").lower()).strip()


def _fifth(us, recs):
    """The weakest fifth's strength over these units' chunks, reviewed ones too, as the page's marks draw it."""
    import glossdoubt
    got = [(recs.get("%s#%s" % (u["key"], ch["j"])), ch) for u in us for ch in u["chunks"] if ch.get("inside", True)]
    return glossdoubt._fifth(glossdoubt.drawn((rec.get("evidence") or {}).get("en")) for rec, ch in got
                             if rec and _belongs(rec, ch))


def candidates(surface, where, us=None, recs=None, whole=None, level=None):
    """Every chunk the review could read at a level: [{"unit", "chunk", "addr", "why": [(key, words)], "marked": the page
    marks it (a reason of lib/glossdoubt.py's), "score", "strength"}], ranked ("all": in the text's order); and the number
    of glossed chunks.  `whole`: the whole text's units where `us` is a part's, so its weakest fifth is the one the page
    marks by."""
    import glossdoubt
    level = level_of(level)
    if us is None:
        us, recs, _names = units(surface, where)
    if surface == "deck":
        import wordreview
        return wordreview.candidates(us, recs, level if level in wordreview.LEVELS else wordreview.LEVELS[-1])
    live, glossed = _live(us, recs, level)
    cut = _fifth(whole if whole is not None else us, recs)
    common = _common(whole if whole is not None else us, recs) if level == "odd" else set()
    out = []
    for u, ch, addr, doubt in live:
        marked = bool(glossdoubt.reasons(doubt, cut)) and _standing(recs.get(addr)) < 0
        why = reasons(doubt, cut)
        if level != LEVELS[0]:
            have = {w for _k, w in why}
            why = why + [x for x in signs(recs.get(addr)) if x[1] not in have]
        counted = [k for k, _w in why if marked or k not in common]
        if not (marked if level == LEVELS[0] else counted or level == "all"):
            continue
        s = (doubt.get("share") or {}).get("strength")
        s = float(s) if isinstance(s, (int, float)) else 0.0
        out.append({"unit": u, "chunk": ch, "addr": addr, "why": why, "doubt": doubt, "strength": s, "marked": marked,
                    "place": len(out), "score": sum(WEIGHT[k] for k, _w in why if k not in common) + (1.0 - min(1.0, max(0.0, s)))})
    if level != "all":
        out.sort(key=lambda c: (-c["score"], c["strength"]))
    return out, glossed


def _live(us, recs, level="doubted"):
    """([(unit, chunk, address, doubt or {})] of the chunks Parseh glossed that no review at this level or a higher one
    has read, how many chunks are glossed)."""
    live, glossed = [], 0
    for u in us:
        for ch in u["chunks"]:
            if not ch.get("inside", True):          # a part's sentence's chunk outside the part
                continue
            if not ch["vals"].get("en", "").strip():
                continue
            glossed += 1
            addr = "%s#%s" % (u["key"], ch["j"])
            rec = recs.get(addr)
            if not _own(rec, ch) or _standing(rec) >= LEVELS.index(level) or not ch.get("glossable", True):
                continue
            doubt = ((rec.get("evidence") or {}).get("en") or {}).get("doubt")
            live.append((u, ch, addr, doubt if isinstance(doubt, dict) else {}))
    return live, glossed


def line_said(surface, where, us=None, recs=None, part=None):
    """WHY NOTHING MAY BE MARKED (a0.8.7): the old line records no doubt, so where a text was glossed on it the review
    has nothing to read and the quiet mark nothing to draw -> {"recorded": the chunks whose doubt the joint line kept,
    "own": the chunks whose gloss, as it stands, Parseh itself wrote (0: an AI assistant or a person did),
    "pair_doubt": its row has the old line record what it knows (glossing.OLD_DOUBT: then a text with nothing recorded was
    not glossed by Parseh, or before that), "pair_joint": the pair's row has the joint line at all (lib/glosspairs.json; a pair kept on the old line by measure
    has not), "pair_key": "<code>-<gloss>", the id of its card in Settings -> Reading help}."""
    if us is None:
        us, recs, _names = units(surface, where, part)
    if surface == "deck":           # its doubts are read from the pack itself: none is recorded, and none can be missing
        own = sum(1 for u in us for ch in u["chunks"] if _own(recs.get("%s#%s" % (u["key"], ch["j"])), ch))
        return {"recorded": None, "own": own, "pair_joint": True, "pair_doubt": True, "pair_key": where}
    n = own = 0
    for u in us:
        for ch in u["chunks"]:
            if not ch.get("inside", True):
                continue
            rec = recs.get("%s#%s" % (u["key"], ch["j"]))
            own += _own(rec, ch)
            doubt = (((rec or {}).get("evidence") or {}).get("en") or {}).get("doubt")
            if isinstance(doubt, dict) and (doubt.get("joint") == "whole" or isinstance(doubt.get("old"), dict)):
                n += 1
    code, gloss, _variety = language(surface, where)
    try:
        import glossing
        row = glossing._pair_rows().get("%s-%s" % (code, gloss)) or {}
        joint, old = bool(row.get("joint")), bool(row.get("doubt"))
    except Exception:                   # noqa: BLE001  no answer: said as a pair kept on the old line
        joint = old = False
    return {"recorded": n, "own": own, "pair_joint": joint, "pair_doubt": old, "pair_key": "%s-%s" % (code, gloss)}


def _budget(glossed, doubtful, share=None, count=None):
    if count is not None:
        if isinstance(count, bool) or not isinstance(count, int) or count < 1:
            raise Refused("the number of passages is a whole number from 1")
        n = count
    else:
        share = SHARE_DEFAULT if share is None else share
        if isinstance(share, bool) or not isinstance(share, (int, float)) or not 0 < share <= 1:
            raise Refused("the share of the text is between 1 and 100 %")
        n = max(1, int(round(glossed * share)))
    return max(0, min(n, doubtful, COUNT_MOST))


def _read(surface, where, part, older=False):
    """What a selection reads, once for every level: (units, records, names, the whole's units where a part is asked,
    the language).  `older`: the glosses whose line was not kept are Parseh's, the person says."""
    us, recs, names = units(surface, where, part)
    whole = units(surface, where)[0] if _part(part) else None
    return us, _vouched(whole or us, recs) if older else recs, names, whole, language(surface, where)


def _chosen(surface, where, read, level, share, count):
    """-> (the level's candidates, those within the budget in the order the folder has them, the glossed chunks)."""
    us, recs, _names, whole, _lang = read
    cands, glossed = candidates(surface, where, us, recs, whole, level)
    if level == "all":
        return cands, cands[:COUNT_MOST], glossed
    chosen = cands[:_budget(glossed, len(cands), share, count)]
    if level != LEVELS[0]:              # many to a sentence: read in the text's order, its translation said once
        chosen.sort(key=lambda c: c["place"])
    return cands, chosen, glossed


def _lines(surface, where, read, chosen, level):
    if surface == "deck":
        import wordreview
        return wordreview.lines(where, chosen)
    us, recs, _names, _whole, (code, gloss, variety) = read
    out, was, dicts = [], None, {}
    ids = {c["addr"]: "r%d" % (k + 1) for k, c in enumerate(chosen)}
    for k, c in enumerate(chosen):
        l = _line(surface, us, recs, c, code, gloss, variety, "r%d" % (k + 1), dicts, ids)
        if level != LEVELS[0]:
            if was == c["unit"]["key"]:         # the skill says it: `tl` stands on a sentence's first passage alone
                l.pop("tl", None)
            was = c["unit"]["key"]
        out.append(l)
    return out


def select(surface, where, share=None, count=None, part=None, level=None, older=False):
    """The chunks an AI assistant is given at a level, within the budget -> {"level", "chunks": [candidate], "lines",
    "glossed", "doubtful": how many the level would read with no budget, "marked": those the page marks, "tokens": about
    how many an agent reads}.  `tokens` counts the lines as prepare writes them.  With a part, all of it is the part's:
    its glossed chunks, its doubtful, the share of it, its tokens."""
    level = level_of(level)
    read = _read(surface, where, part, older)
    cands, chosen, glossed = _chosen(surface, where, read, level, share, count)
    lines = _lines(surface, where, read, chosen, level)
    code, gloss, variety = read[4]
    return {"level": level, "chunks": chosen, "lines": lines, "glossed": glossed, "doubtful": len(cands),
            "marked": sum(1 for c in cands if c["marked"]),
            "tokens": tokens(lines, _review_md(surface, where, code, gloss, variety, read[2], len(lines), part, level,
                                               len(cands) - len(lines), chosen)),
            "names": read[2]}


def offer(surface, where, share=None, count=None, part=None, level=None, older=False):
    """What each level would send, before one is chosen -> {"levels": [{"id", "name", "say", "chunks", "of": how many
    there are with no budget, "kept": those a review found right at this level or above, "tokens"}], "most": a folder's
    ceiling, "level", and that level's "chunks", "doubtful" (its "of") and "tokens"}; and the glosses here, so that the
    numbers add up: "glossed" = "wrote" (Parseh's as they stand) + "corrected" (by a review: not sent again) + "older"
    (Parseh's line was not kept; the person may include them, then they are in "wrote" too) + those a person or an
    assistant wrote.  "marked": by the page; "read": by a review; "signless": Parseh's own whose smaller signs were not
    kept.  A long level's tokens are counted from SAMPLE of its lines."""
    level_of(level)
    read = _read(surface, where, part, older)
    code, gloss, variety = read[4]
    out, glossed, marked = [], 0, 0
    say = levels_of(surface)
    for lv in say:
        cands, chosen, glossed = _chosen(surface, where, read, lv, share, count)
        if lv == LEVELS[0]:
            marked = len(cands)
        # whole sentences of the sample, spread over the selection: a sentence's first passage has its translation
        step = max(1, len(chosen) // SAMPLE)
        some = chosen if step == 1 else [c for k in range(0, len(chosen), step * 8) for c in chosen[k:k + 8]]
        lines = _lines(surface, where, read, some, lv)
        md = _review_md(surface, where, code, gloss, variety, read[2], len(chosen), part, lv, len(cands) - len(chosen),
                        chosen)
        base = tokens([], md)
        per = tokens(lines, md) - base
        out.append({"id": lv, "name": say[lv][0], "say": say[lv][1], "chunks": len(chosen),
                    "of": len(cands), "tokens": int(round(base + per * len(chosen) / float(len(some)))) if some else 0})
    here = [(read[1].get("%s#%s" % (u["key"], ch["j"])), ch) for u in read[0] for ch in u["chunks"]
            if ch.get("inside", True) and ch["vals"].get("en", "").strip()]
    own = [rec for rec, ch in here if _own(rec, ch)]
    for k, l in enumerate(out):
        l["kept"] = sum(1 for rec in own if _standing(rec) >= k)
    then = units(surface, where, part)[1] if older else None        # the records as they are, before the person's word
    old = sum(1 for u in read[0] for ch in u["chunks"] if ch.get("inside", True) and ch["vals"].get("en", "").strip()
              and _lineless((then or read[1]).get("%s#%s" % (u["key"], ch["j"])), ch))
    one = out[min(len(out) - 1, LEVELS.index(level_of(level)))]
    return {"levels": out, "most": COUNT_MOST, "glossed": glossed, "wrote": len(own), "marked": marked,
            "read": sum(1 for rec, _ch in here if _standing(rec) >= 0),
            "corrected": sum(1 for rec, ch in here if _standing(rec) == CHANGED and _belongs(rec, ch)),
            "older": old, "older_in": bool(older), "signless": sum(1 for rec in own if rec.get("signless") and _standing(rec) < 1),
            "level": one["id"], "chunks": one["chunks"], "doubtful": one["of"], "tokens": one["tokens"]}


def tokens(lines, review_md=""):
    """About how many tokens a review takes: read, the skill and REVIEW.md once and each chunk's line; written, its
    answers.  What an assistant's own program loads for itself is not counted: it is not Parseh's, and differs."""
    fixed = FIXED_TOKENS_MEASURED
    if fixed is None:
        fixed = (len(_skill_text().encode("utf-8")) + len(review_md.encode("utf-8"))) / BYTES_PER_TOKEN_EN + WRITTEN_ONCE
    per = sum(len(json.dumps(l, ensure_ascii=False).encode("utf-8")) for l in lines) / BYTES_PER_TOKEN
    return int(round(fixed + per + WRITTEN_PER * len(lines)))



# ------------------------------------------------------------------------------------------- one chunk's line
def _clip(s, n):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    return s if len(s) <= n else s[:n - 1].rstrip() + "…"


def _gloss_of(ch, L):
    v = ch["vals"]
    out = {"en": v.get("en", "")}
    if v.get("tr"):
        out["tr"] = v["tr"]
    if v.get("voc"):
        out["voc"] = v["voc"]
    if getattr(L, "reading", False) and v.get("kana"):
        out["kana"] = v["kana"]
    return out


def _line(surface, us, recs, c, code, gloss, variety, rid, dicts=None, ids=None):
    """One chunk asked, as the folder's line holds it (the keys are the skill's: references in SKILL.md).  NOTHING IS
    SAID TWICE in a folder: a reason is its key, REVIEW.md has its words (_signs_said); a neighbour asked too is its id
    (`ids`: {addr: id}); a definition given in a line before is pointed at there (`dicts`, _dict_lines)."""
    L = languages.get_or_default(code)
    u, ch, doubt = c["unit"], c["chunk"], c["doubt"]
    chs = u["chunks"]
    k = next(i for i, x in enumerate(chs) if x is ch)
    sep = L.word_sep
    marked = sep.join(("⟦%s⟧" % x["fa"]) if x is ch else x["fa"] for x in chs)
    line = {"id": rid, "fa": ch["fa"], "s": marked, "now": _gloss_of(ch, L)}
    if c["why"]:
        line["why"] = [w for w, _said in c["why"]]
    for name, at in (("before", k - 1), ("after", k + 1)):
        if 0 <= at < len(chs):
            line[name] = (ids or {}).get("%s#%s" % (u["key"], chs[at]["j"])) or \
                "%s = %s" % (chs[at]["fa"], chs[at]["vals"].get("en", ""))
    share = doubt.get("share") if isinstance(doubt.get("share"), dict) else {}
    tl = _sentence_tl(u, recs)
    if not tl and isinstance(u.get("translation"), dict) and u["translation"].get("text"):
        tl = {u["translation"].get("by") or "translator": u["translation"]["text"]}
    if tl:
        line["tl"] = {str(p): _clip(t, 400) for p, t in tl.items()}
    cands = share.get("cands") if isinstance(share.get("cands"), dict) else {}
    if cands:
        line["shares"] = {str(p): ("%s (%.2f)" % (x.get("text") or "—", x["strength"])
                                   if isinstance(x, dict) and isinstance(x.get("strength"), (int, float))
                                   else (x.get("text") if isinstance(x, dict) else str(x)) or "—")
                          for p, x in cands.items()}
        if share.get("by"):
            line["took"] = str(share["by"])
    elif not tl and c["why"]:
        line["shares"] = "not recorded"
    rec = recs.get(c["addr"]) or {}
    words = _dict_lines(code, gloss, variety, rec.get("words") or [], ch["fa"], L, dicts, rid)
    if words.get("lines"):
        line["dict"] = words["lines"]
    if words.get("whole"):
        line["quoted"] = words["whole"]
    links = doubt.get("links") or []
    if links:
        line["units"] = ["%s (%s) said with %s" % (x.get("lemma"), x.get("kind"),
                                                   ", ".join("«%s»" % chs[w]["fa"] for w in x.get("with") or ()
                                                             if isinstance(w, int) and 0 <= w < len(chs)) or "—")
                         for x in links if isinstance(x, dict)]
    return line


def _sentence_tl(u, recs):
    """The sentence's translations: kept ONCE, on the doubt of its first chunk Parseh wrote (glossing._joint_chunk)."""
    for c in u["chunks"]:
        d = (((recs.get("%s#%s" % (u["key"], c["j"])) or {}).get("evidence") or {}).get("en") or {}).get("doubt")
        if isinstance(d, dict) and isinstance(d.get("tl"), dict) and d["tl"]:
            return d["tl"]
    return {}


SENSES_MOST, OWN_MOST, DEF_MOST = 4, 2, 90


def _dict_lines(code, gloss, variety, words, fa, L, seen=None, rid=""):
    """The dictionary lines of a chunk's words: {"lines": ["lemma (pos): the equivalent kept; other senses: …"],
    "whole": [an entry of a source never derived from, WHOLE, with its credit]}.  The words the engine kept where
    the record has them, else the chunk's own words.  `seen`: what was looked up for the lines before it, and the id of
    the line that said it: a later line (`rid`) names that id in its place."""
    seen = {} if seen is None else seen

    def once(kind, lemma, ask):
        if (kind, lemma) not in seen:
            seen[(kind, lemma)] = ask()
        return seen[(kind, lemma)]
    lemmas = []
    for w in words or ():
        if isinstance(w, dict) and w.get("lemma"):
            lemmas.append((w["lemma"], w.get("upos") or "", w.get("equivalent") or "",
                           ((w.get("sense") or {}).get("definition") or "")))
    if not lemmas:
        parts = fa.split(L.word_sep) if L.word_sep else [fa]
        lemmas = [(re.sub(r"[^\w\u200c-]+", "", p), "", "", "") for p in parts[:6]]
        lemmas = [x for x in lemmas if x[0]]
    out, whole = [], []
    for lemma, upos, eq, sense in lemmas[:8]:
        bits = []
        if eq:
            bits.append("kept: " + _clip(eq, 60))
        elif sense:
            bits.append("kept: " + _clip(sense, 60))
        others = []
        try:
            import glosslexicon
            for s in once("senses", lemma, lambda: glosslexicon.senses(code, gloss, lemma, variety)[:SENSES_MOST]):
                e = [x.get("text") for x in s.get("equivalents") or () if x.get("text")][:2]
                if e:
                    others.append(_clip(", ".join(e), 50))
        except Exception:                               # noqa: BLE001 -- a lexicon not there: none of its lines
            pass
        if others:
            bits.append("senses: " + "; ".join(dict.fromkeys(others)))
        # THE LANGUAGE'S OWN DICTIONARY only for a word the bilingual one gives no sense of (a0.8.8): half of a folder's
        # weight, and the reviews made without it were not worse for it (docs/glossing.md has the numbers)
        own = []
        try:
            import owndict
            for e in () if others else once("own", lemma, lambda: owndict.entries(code, lemma, quoted=True)[:OWN_MOST]):
                if owndict.whole_only(e.get("source") or ""):
                    cr = owndict.credit(e.get("source") or "")
                    if cr and rid and seen.setdefault(("quoted", lemma), rid) != rid:
                        whole.append({"headword": e.get("headword"), "at": seen[("quoted", lemma)]})
                    elif cr:                            # WHOLE and credited, or not at all
                        whole.append({"entry": {"headword": e.get("headword"), "pos": e.get("pos"),
                                                "senses": [s.get("definition") for s in e.get("senses") or ()],
                                                "examples": [x for s in e.get("senses") or ()
                                                             for x in s.get("examples") or ()]},
                                      "credit": cr})
                    continue
                defs = [_clip(s.get("definition"), DEF_MOST) for s in (e.get("senses") or ())[:3]
                        if s.get("definition")]
                if defs:
                    own.append("%s%s: %s" % (e.get("headword") or lemma, " (%s)" % e["pos"] if e.get("pos") else "",
                                             " | ".join(defs)))
        except Exception:                               # noqa: BLE001 -- no own dictionary: none of its lines
            pass
        if own:
            bits.append("own dictionary: " + " / ".join(own))
            # long, and the word's alone whatever the passage: once a folder.  The senses are short, and stand each time
            if rid and seen.setdefault(("said", lemma), rid) != rid:
                bits[-1] = "own dictionary: at %s" % seen[("said", lemma)]
        if bits:
            out.append("%s%s: %s" % (lemma, " (%s)" % upos.lower() if upos else "", " — ".join(bits)))
    return {"lines": out, "whole": whole}


# ------------------------------------------------------------------------------------------- the folder
def name_of(surface, where):
    """review/<this>: the surface and a short name, and a hash of where it is, so two never meet; an entry's, by its
    content (_entry_name)."""
    if surface == "entry":
        eid = _entry_where(where)[2]
        return _sent_name(eid) if eid.startswith(SENT) else _entry_name(*_entry_said(where))
    real = where if surface in NAMED else os.path.realpath(where)
    base = re.sub(r"[^A-Za-z0-9_-]+", "-", os.path.basename(str(real).rstrip("/")))[:40].strip("-") or "text"
    return "%s-%s-%s" % (surface, base, hashlib.sha1(str(real).encode("utf-8")).hexdigest()[:6])


def _home(surface, where):
    return _entry_home(where) if surface == "entry" else os.path.join(STORE, name_of(surface, where))


def folder_of(surface, where):
    return os.path.join(_home(surface, where), "folder")


def _state_path(surface, where):
    return os.path.join(_home(surface, where), "state.json")


def _load(p):
    """A review's state file, or None where there is none that can be read."""
    try:
        with open(p, encoding="utf-8") as f:
            st = json.load(f)
        if isinstance(st, dict) and st.get("v") == STATE_V:
            return st
    except (OSError, ValueError):
        pass
    return None


def _new_state():
    return {"v": STATE_V, "asked": {}, "applied": [], "taken": []}


def _read_state(surface, where):
    return _load(_state_path(surface, where)) or _new_state()


def _write_state(surface, where, st):
    _write_json(_state_path(surface, where), st)


def _write_json(p, st):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)
    os.replace(tmp, p)


WHAT = {"book": "a book", "video": "a video", "text": "a short text", "entry": "a dictionary entry",
        "deck": "a practice deck"}
NOUN = {"book": "book", "video": "video", "text": "text", "entry": "entry", "deck": "deck"}


def request(surface, where, code, gloss, variety, level=None):
    """THE ONE LINE that calls the skill, as every Parseh request begins, with the folder's path in it."""
    import skills
    sk = skills.build("parseh-review")
    fields = ([("variety", variety)] if variety else []) + [("level", skills.REVIEW_LEVELS[level_of(level)][0]),
                                                             ("folder", folder_of(surface, where))]
    return skills.render_header(sk.name, sk.version, sk.hash, skills.WHAT[surface + "-review"], (code, gloss),
                                fields=fields, note=False)


def remove(surface, where):
    """The folder taken away (Remove this review folder); the list of changes made, and their Take back, stay."""
    d = folder_of(surface, where)
    if os.path.isdir(d):
        shutil.rmtree(d)
    st = _read_state(surface, where)
    st["asked"], st["taken"] = {}, []
    _write_state(surface, where, st)
    return {"ok": True}


def part_said(surface, part):
    """A part in words, for REVIEW.md and the page: the page's own words where it sent them."""
    p = _part(part)
    if not p:
        return "the whole %s" % NOUN[surface]
    what = {"book": ("chunk", "chunks"), "video": ("caption", "captions")}.get(surface, ("sentence", "sentences"))
    n = "%s %d" % (what[0], p[0] + (surface in STORED)) if p[0] == p[1] else \
        "%s %d to %d" % (what[1], p[0] + (surface in STORED), p[1] + (surface in STORED))
    return "%s (%s)" % (p[2], n) if p[2] else n


def _signs_said(chosen):
    """The words of every reason the folder's passages carry, once (the lines hold the keys)."""
    said = dict(x for c in chosen for x in c["why"])
    return ["", "## Why Parseh was unsure (`why`)", ""] + ["- `%s`: %s." % x for x in sorted(said.items())] if said else []


def _review_md(surface, where, code, gloss, variety, names, n, part=None, level=None, left=0, chosen=()):
    L, G = languages.get_or_default(code), languages.get_or_default(gloss)
    import skills
    try:
        head = request(surface, where, code, gloss, variety, level)
    except Exception:                                   # noqa: BLE001 -- the folder still says what to do
        head = "Parseh request · parseh-review"
    if surface == "deck":
        import wordreview
        return "\n".join(wordreview.review_md(head, L, G, variety, n, level_of(level), left, _signs_said(chosen))) + "\n"
    said, asks = skills.REVIEW_LEVELS[level_of(level)]
    lines = [head, "", "# Review of Parseh's glosses of %s" % WHAT[surface], "",
             "Language: %s (%s), glossed in %s (%s)%s." % (L.name, code, G.name, gloss,
                                                          ", variety %s" % variety if variety else ""),
             "Part of the %s asked: %s." % (NOUN[surface],
                                            part_said(surface, part)),
             "Passages to review: %d, in chunks.jsonl, one JSON object a line." % n
             + (" %d more are left for another folder, after this one." % left if left and level == "all" else ""),
             "", "## The level: %s" % said, "", asks, "",
             "Follow the skill/SKILL.md of this folder (a parseh-review skill installed before may not know the level: "
             "then what stands above is what this folder asks). Write your answers into answers.jsonl, one JSON object a line, then say so to "
             "the person: they take the answers in from Parseh's page."] + _signs_said(chosen) + [""]
    block = glossjob.names_block(names, "book" if surface == "book" else "text", G.name)
    if block:
        lines.extend(block)                             # the one writer, as the outside AI's gloss request has it
    else:
        lines.append("No names are kept for this %s." % ("book" if surface == "book" else "text"))
    return "\n".join(lines) + "\n"


def _skill_text():
    import skills
    try:
        return skills.build("parseh-review").files["SKILL.md"]
    except Exception:                                   # noqa: BLE001
        return ""


def _answers_path(surface, where):
    return os.path.join(folder_of(surface, where), "answers.jsonl")


def _waiting(surface, where):
    """How many answer lines the folder holds that were not taken in."""
    st = _read_state(surface, where)
    taken = set(st.get("taken") or ())
    n = 0
    for x in _answer_lines(surface, where)[0]:
        if isinstance(x, dict) and x.get("id") in st.get("asked", {}) and x.get("id") not in taken:
            n += 1
    return n


def _same_part(a, b):
    pa, pb = _part(a), _part(b)
    return (pa and pa[:2]) == (pb and pb[:2])


def prepare(surface, where, share=None, count=None, replace=False, part=None, level=None, older=False):
    """Write the folder for the chunks select() chooses -> {"folder", "chunks", "glossed", "doubtful", "tokens"}.
    Answers in the folder not taken in yet are not thrown away unless `replace`.  ANOTHER PART while one is asked and
    not all taken in is refused, `replace` or not: the assistant may be writing that one's answers now."""
    level = level_of(level)
    if level not in levels_of(surface):
        raise Refused("no such level of review")
    st0 = _read_state(surface, where)
    open_ = [i for i in (st0.get("asked") or {}) if i not in set(st0.get("taken") or ())]
    if open_ and os.path.isdir(folder_of(surface, where)) and not _same_part(st0.get("part"), part):
        raise Refused("the folder holds a review of %s still open (%d passage%s asked): take its answers in, or "
                      "remove the folder, before preparing %s" % (
                          part_said(surface, st0.get("part")), len(open_), "" if len(open_) == 1 else "s",
                          part_said(surface, part)))
    if not replace and _waiting(surface, where):
        raise Refused("the folder holds answers not taken in yet: take them in first")
    code, gloss, variety = language(surface, where)
    got = select(surface, where, share, count, part, level, older)
    if not got["lines"]:
        raise Refused("nothing here is left to review at this level" if level == "all" else
                      "nothing here is doubtful enough to review: every passage Parseh was unsure of has been "
                      "reviewed, or none was. A higher level reads more")
    d = folder_of(surface, where)
    if os.path.isdir(d):
        for n in ("REVIEW.md", "chunks.jsonl", "answers.jsonl", os.path.join("skill", "SKILL.md")):
            p = os.path.join(d, n)
            if os.path.isfile(p):
                os.remove(p)
    os.makedirs(os.path.join(d, "skill"), exist_ok=True)
    md = _review_md(surface, where, code, gloss, variety, got["names"], len(got["lines"]), part, level,
                    got["doubtful"] - len(got["lines"]), got["chunks"])
    with open(os.path.join(d, "REVIEW.md"), "w", encoding="utf-8") as f:
        f.write(md)
    with open(os.path.join(d, "chunks.jsonl"), "w", encoding="utf-8") as f:
        for l in got["lines"]:
            f.write(json.dumps(l, ensure_ascii=False) + "\n")
    with open(os.path.join(d, "answers.jsonl"), "w", encoding="utf-8") as f:
        f.write("")
    with open(os.path.join(d, "skill", "SKILL.md"), "w", encoding="utf-8") as f:
        f.write(_skill_text())
    st = _read_state(surface, where)
    st.update(surface=surface, where=where, code=code, gloss=gloss, made=time.time(), taken=[], part=part, level=level,
              asked={l["id"]: {"addr": c["addr"], "key": c["unit"]["key"], "j": c["chunk"]["j"], "fa": c["chunk"]["fa"],
                               "now": dict(c["chunk"]["vals"]), "why": [k for k, _w in c["why"]]}
                     for l, c in zip(got["lines"], got["chunks"])})
    if surface == "entry":
        st.update(zip(("source", "word"), _entry_said(where)[2:4]))
    _write_state(surface, where, st)
    return {"ok": True, "folder": d, "chunks": len(got["lines"]), "glossed": got["glossed"],
            "doubtful": got["doubtful"], "tokens": got["tokens"], "part": part_said(surface, part),
            "level": level, "level_name": levels_of(surface)[level][0]}


# ------------------------------------------------------------------------------------------- the way back
def _answer_lines(surface, where):
    """-> ([object or the line's fault], [faults]) of answers.jsonl, read leniently: a JSON array, or a fenced
    block, is read too."""
    p = _answers_path(surface, where)
    try:
        with open(p, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return [], []
    text = re.sub(r"^\s*```[a-z]*\s*$", "", text, flags=re.M).strip()
    if not text:
        return [], []
    if text.startswith("["):
        try:
            got = json.loads(text)
            return [x for x in got], []
        except ValueError:
            pass
    out, bad = [], []
    for n, l in enumerate(text.split("\n"), 1):
        l = l.strip().rstrip(",")
        if not l:
            continue
        try:
            out.append(json.loads(l))
        except ValueError:
            bad.append({"where": "line %d of answers.jsonl" % n, "why": "it is not one JSON object"})
    return out, bad


def _norm(s):
    import unicodedata
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(s or ""))).strip()


def check(asked, live, a, L):
    """One answer held to what was asked -> (verdict, values or why): ("keep", None), ("change", {field: value}),
    or ("drop", why).  `live` is the chunk as it stands now (None: not there any more)."""
    if live is None:
        return "drop", "the passage is not in the text any more"
    if a.get("fa") is not None and _norm(a.get("fa")) != _norm(asked["fa"]):
        return "drop", "the answer is about other words («%s»), not «%s»" % (_clip(a.get("fa"), 30), asked["fa"])
    if _norm(live["fa"]) != _norm(asked["fa"]):
        return "drop", "the passage's words changed since the folder was made"
    if any(_norm(live["vals"].get(f)) != _norm(asked["now"].get(f)) for f in FIELDS):
        return "drop", "the gloss was changed since the folder was made: the change made meanwhile stays"
    if a.get("keep") is True:
        return "keep", None
    if a.get("drop") is True and live.get("drop"):      # a deck's alone (lib/wordreview.py): not taught with this meaning
        return "change", {"en": ""}
    new = {}
    for f in FIELDS:
        if f not in a:
            continue
        v = a[f]
        if not isinstance(v, str):
            return "drop", "%s must be text" % f
        if "\n" in v or len(v) > FIELD_MOST:
            return "drop", "%s must be one line of at most %d characters" % (f, FIELD_MOST)
        if f == "kana" and not getattr(L, "reading", False):
            continue
        new[f] = v.strip()
    if not new:
        return "drop", "the answer says neither keep nor any gloss"
    if "en" in new and not new["en"]:
        return "drop", "the answer leaves the meaning empty"
    changes = {f: v for f, v in new.items() if _norm(v) != _norm(live["vals"].get(f))}
    if not changes:
        return "keep", None
    return "change", changes


def take(surface, where):
    """Read answers.jsonl, check each answer, write what passes, mark every chunk answered as reviewed ->
    {"changed": [{"n", "fa", "before", "after", "why", "class"}], "kept": [...], "dropped": [{"where", "why"}]}."""
    import pathlock
    st = _read_state(surface, where)
    if not st.get("asked"):
        raise Refused("no folder was prepared for this %s" % ("text" if surface == "text" else surface))
    if surface == "entry":
        _entry_sentences(where)                     # an entry gone, or a dictionary never derived from: refused
    lines, bad = _answer_lines(surface, where)
    if not lines and not bad:
        raise Refused("answers.jsonl is empty: the AI assistant has not written its answers yet")
    code, _gloss, _v = language(surface, where)
    L = languages.get_or_default(code)
    taken = set(st.get("taken") or ())
    dropped, kept, plan = list(bad), [], {}
    seen = {}
    for n, a in enumerate(lines, 1):
        if not isinstance(a, dict) or not isinstance(a.get("id"), str):
            dropped.append({"where": "answer %d" % n, "why": "it has no \"id\""})
            continue
        if a["id"] not in st["asked"]:
            dropped.append({"where": "answer %d" % n, "why": "%s was not asked: only the passages in chunks.jsonl "
                            "are taken in" % _clip(a["id"], 20)})
            continue
        if a["id"] in taken:
            continue
        seen[a["id"]] = a                               # a later line about the same passage wins
    lock = pathlock.held(where) if surface not in NAMED else _text_lock()
    with lock:
        us, recs, _names = units(surface, where)
        live = {"%s#%s" % (u["key"], c["j"]): (u, c) for u in us for c in u["chunks"]}
        for rid, a in seen.items():
            q = st["asked"][rid]
            u, c = live.get(q["addr"], (None, None))
            verdict, got = check(q, c, a, L)
            label = {"where": "«%s»" % q["fa"], "id": rid}
            if verdict == "drop":
                dropped.append(dict(label, why=got))
            elif verdict == "keep":
                kept.append(dict(label, why=_clip(a.get("why"), 200)))
                plan.setdefault(q["key"], []).append((rid, q, u, c, None, a))
            else:
                plan.setdefault(q["key"], []).append((rid, q, u, c, got, a))
        changed = []
        for key, items in plan.items():
            done, drop = _write(surface, where, items, recs, level_of(st.get("level")))
            dropped += drop
            for rid, q, u, c, got, a, old in done:
                taken.add(rid)
                if got is None:
                    continue
                st["applied"].append({"n": len(st["applied"]) + 1, "id": rid, "addr": q["addr"], "fa": q["fa"],
                                      "before": {f: c["vals"].get(f, "") for f in got},
                                      "after": got, "record": old, "at": time.time(),
                                      "why": _clip(a.get("why"), 300),
                                      "class": a.get("class") if a.get("class") in CLASSES else "other"})
                changed.append(st["applied"][-1])
        st["taken"] = sorted(taken)
        _write_state(surface, where, st)
    if changed and surface == "book" and glossjob.REBUILD:
        glossjob.REBUILD(where)
    return {"ok": True, "changed": [_shown(x) for x in changed], "kept": kept, "dropped": dropped,
            "line": _said(len(changed), len(kept), len(dropped))}


def _said(c, k, d):
    return "%d changed, %d found right, %d not taken in" % (c, k, d)


def _shown(x):
    return {k: x.get(k) for k in ("n", "id", "fa", "before", "after", "why", "class", "undone")}


class _text_lock(object):
    def __enter__(self):
        import texts
        texts._LOCK.acquire()

    def __exit__(self, *a):
        import texts
        texts._LOCK.release()


def _write(surface, where, items, recs, level):
    """One sentence's answers written -> (done [(rid, q, u, c, changes or None, a, the record before)], dropped)."""
    if surface == "deck":
        import wordreview
        return wordreview.write(where, items, level)
    if surface in STORED:
        return _write_text(surface, where, items, level, recs)
    import glossregion as GR
    u = items[0][2]
    vals = {c["j"]: dict(c["vals"]) for c in u["chunks"]}
    for _rid, _q, _u, c, got, _a in items:
        if got:
            vals[c["j"]].update(got)
    dropped, done = [], []
    if any(got for *_x, got, _a in items):
        entry = {"chunks": [dict({"fa": c["fa"]}, **{f: vals[c["j"]].get(f, "") for f in FIELDS})
                            for c in u["chunks"]]}
        import glossland
        first, last = (u["first"], u["last"]) if surface == "book" else (u["key"], u["key"])
        before = glossland.region(surface, where, first, last, "regloss")
        if surface == "book":
            entry["at"] = u["address"]["at"]
            r = GR.book_apply(where, first, last, glossland.answer("book", [entry]), regloss=True, confirm=True)
            wrote = {(u["key"], c["j"]) for c in u["chunks"] if c.get("n") in set(r.get("written") or ())}
        else:
            entry.update(i=u["address"]["i"], start=u["address"]["start"])
            r = GR.video_apply(where, first, last, glossland.answer("video", [entry]), regloss=True, confirm=True)
            wrote = {(u["key"], j) for _i, j in r.get("written") or ()}
        after = glossland.region(surface, where, first, last, "regloss")
        glossjob.record_llm(surface, where, before, after)
        said = {x.get("chunk"): x.get("why") for x in r.get("dropped") or () if x.get("chunk") is not None}
    else:
        wrote, said = set(), {}
    doc = glossjob.read_record(where)
    chunks = doc.setdefault("chunks", {})
    for rid, q, uu, c, got, a in items:
        old = recs.get(q["addr"])
        if got and (u["key"], c["j"]) not in wrote:
            dropped.append({"where": "«%s»" % q["fa"], "id": rid,
                            "why": said.get(c["j"]) or "Parseh's checks did not take it"})
            continue
        base = old if isinstance(old, dict) else {"fa": c["fa"], "evidence": {}, "words": []}
        rec = glossing.reviewed(base, BY, "changed" if got else "kept", level, sorted(_keys(base)))
        rec["fa"] = c["fa"]
        rec["en"] = (got or {}).get("en", c["vals"].get("en", ""))
        chunks[q["addr"]] = rec
        done.append((rid, q, uu, c, got, a, old))
    glossjob._write_record(where, doc)
    return done, dropped


def _write_text(surface, where, items, level, recs):
    import texts
    import check_annotations as CA
    c_, gloss = _store_of(surface, where)
    L = languages.get_or_default(c_)
    u = items[0][2]
    p = os.path.join(texts._pair_dir(c_, gloss), texts.sentence_hash(c_, gloss, u["s"]) + ".json")
    rec = texts._read(p) or {}
    chs = [dict(x) for x in rec.get("chunks") or ()]
    done, dropped = [], []
    for rid, q, uu, c, got, a in items:
        j = c["j"]
        if j >= len(chs):
            dropped.append({"where": "«%s»" % q["fa"], "id": rid, "why": "the passage is not in the text any more"})
            continue
        old = dict(chs[j])
        new = dict(old)
        if got:
            new.update(got)
            errs = []
            try:
                CA.check_chunk(dict(new), "the sentence's chunk %d" % (j + 1), errs.append, lambda w: None, L)
                before = []
                CA.check_chunk(dict(old), "the sentence's chunk %d" % (j + 1), before.append, lambda w: None, L)
                errs = [e for e in errs if e not in before]
            except Exception as e:                      # noqa: BLE001
                errs = [str(e)]
            if errs:
                dropped.append({"where": "«%s»" % q["fa"], "id": rid, "why": "; ".join(errs)[:300]})
                continue
            new.pop("doubt", None)
            new.pop("signs", None)
        new["reviewed"] = glossing.review_mark(old, BY, "changed" if got else "kept", level,
                                               sorted(_keys(recs[q["addr"]])))
        chs[j] = new
        done.append((rid, q, uu, c, got, a, old))
    if done:
        rec["chunks"] = chs
        if any(d[4] for d in done):
            rec["by"] = "llm"
        rec["at"] = time.time()
        texts._write(p, rec)
    return done, dropped


def take_back(surface, where, n):
    """The change numbered n written back as it was before, its record as it was (so its doubt is marked again)."""
    import pathlock
    st = _read_state(surface, where)
    x = next((a for a in st.get("applied") or () if a.get("n") == n), None)
    if x is None:
        raise Refused("no such change")
    if x.get("undone"):
        raise Refused("that change was taken back already")
    lock = pathlock.held(where) if surface not in NAMED else _text_lock()
    with lock:
        us, recs, _names = units(surface, where)
        live = {"%s#%s" % (u["key"], c["j"]): (u, c) for u in us for c in u["chunks"]}
        u, c = live.get(x["addr"], (None, None))
        if c is None or _norm(c["fa"]) != _norm(x["fa"]):
            raise Refused("the passage is not in the text as it was")
        if any(_norm(c["vals"].get(f)) != _norm(v) for f, v in x["after"].items()):
            raise Refused("the gloss was changed again since: it is left as it is now")
        if surface == "deck":
            import wordreview
            wordreview.back(where, x)
        elif surface in STORED:
            _back_text(surface, where, u, c, x)
        else:
            _back_surface(surface, where, u, c, x)
        x["undone"] = time.time()
        st["taken"] = [i for i in st.get("taken") or () if i != x["id"]]
        _write_state(surface, where, st)
    if surface == "book" and glossjob.REBUILD:
        glossjob.REBUILD(where)
    return {"ok": True, "line": "«%s» is glossed as it was before the review" % x["fa"]}


def _back_surface(surface, where, u, c, x):
    import glossland
    import glossregion as GR
    vals = {k["j"]: dict(k["vals"]) for k in u["chunks"]}
    vals[c["j"]].update(x["before"])
    entry = {"chunks": [dict({"fa": k["fa"]}, **{f: vals[k["j"]].get(f, "") for f in FIELDS}) for k in u["chunks"]]}
    first, last = (u["first"], u["last"]) if surface == "book" else (u["key"], u["key"])
    if surface == "book":
        entry["at"] = u["address"]["at"]
        r = GR.book_apply(where, first, last, glossland.answer("book", [entry]), regloss=True, confirm=True)
    else:
        entry.update(i=u["address"]["i"], start=u["address"]["start"])
        r = GR.video_apply(where, first, last, glossland.answer("video", [entry]), regloss=True, confirm=True)
    if not r.get("wrote"):
        raise Refused("Parseh's checks would not write it back: %s" % "; ".join(
            str(d.get("why")) for d in r.get("dropped") or ()) or "nothing was written")
    doc = glossjob.read_record(where)
    chunks = doc.setdefault("chunks", {})
    if isinstance(x.get("record"), dict):
        chunks[x["addr"]] = x["record"]
    else:
        chunks.pop(x["addr"], None)
    glossjob._write_record(where, doc)


def _back_text(surface, where, u, c, x):
    import texts
    c_, gloss = _store_of(surface, where)
    p = os.path.join(texts._pair_dir(c_, gloss), texts.sentence_hash(c_, gloss, u["s"]) + ".json")
    rec = texts._read(p) or {}
    chs = [dict(k) for k in rec.get("chunks") or ()]
    chs[c["j"]] = dict(x["record"])
    rec["chunks"] = chs
    if rec.get("by") == "llm" and not any(_changed_mark(k.get("reviewed")) for k in chs):
        rec["by"] = "parseh"            # the last change of a review taken back: Parseh's sentence again
    rec["at"] = time.time()
    texts._write(p, rec)


def state(surface, where):
    """What the page draws: the folder, how many were asked and how many answers wait, and every change made."""
    st = _read_state(surface, where)
    d = folder_of(surface, where)
    try:
        line = request(surface, where, *language(surface, where), level=st.get("level")) if os.path.isdir(d) else None
    except Exception:                                   # noqa: BLE001
        line = None
    return {"ok": True, "folder": d if os.path.isdir(d) else None, "request": line,
            "asked": len(st.get("asked") or {}),
            "asked_part": part_said(surface, st.get("part")) if st.get("asked") else None,
            "asked_level": levels_of(surface)[level_of(st.get("level"))][0] if st.get("asked") else None,
            "asked_at": level_of(st.get("level")) if st.get("asked") else None,
            "waiting": _waiting(surface, where) if st.get("asked") else 0,
            "applied": [_shown(x) for x in st.get("applied") or ()]}


# ------------------------------------------------------------------------------------------- the engine's re-gloss
def held(surface, where, glossed, before):
    """A re-gloss by the engine never overwrites a reviewed chunk: each glossed unit's chunk whose record carries the
    reviewed mark (and still belongs to it) is given back its fields as they stand (`before`, glossland.region's
    units) -> the units to land."""
    try:
        recs = glossjob.read_record(where).get("chunks") or {}
    except Exception:                                   # noqa: BLE001
        return glossed
    now = {(str(u["key"]), c["j"]): c for u in before or () for c in u["chunks"]}
    out = []
    for g in glossed or ():
        chunks = []
        for c in g.get("chunks") or ():
            rec = recs.get("%s#%s" % (g["key"], c.get("j")))
            cur = now.get((str(g["key"]), c.get("j")))
            # a person's own edit since (or an LLM's answer pasted for it) wins: the record no longer belongs
            if cur is not None and _reviewed(rec) and _belongs(rec, cur):
                c = dict(c, **{f: cur["vals"].get(f, "") for f in FIELDS if f in c or cur["vals"].get(f)})
            chunks.append(c)
        out.append(dict(g, chunks=chunks))
    return out


def reviewed_any(record):
    """A sentence record of the Texts shelf with a chunk an AI assistant reviewed: Gloss again leaves it whole."""
    return any(isinstance(c, dict) and isinstance(c.get("reviewed"), dict) for c in (record or {}).get("chunks") or ())
