#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE COMPILED LEXICON (workstream C; docs/glossing.md "The compiled lexicon").

One SQLite file per language and learner's language, lexicon/<key>-<gloss>.db, made on the computer and never
synced.  A word (or a unit) is compiled the first time a book, a video or a pack needs it, and kept: for each sense of
the language's own dictionary and of the bilingual one, its equivalents in the learner's language, each with every
source that gave it (`proof`), in the brief's order of trust.

THE ORDER OF TRUST, as built: 1 human translations (a Words pack's meanings earned from sentences, with their counts;
the sentences beside each meaning give `neighbour`), 1b the meanings the pair's sentence collection gives each
lemma (lib/glosscorpus.py, dict's L2: aligned, earned by the builder's constants), 2 the English dictionary's translation tables read backwards
(keyed by English sense; for a learner whose language is not English the same English sense's row in that language),
3 the bilingual dictionary's own senses (English; for another learner through the English tables), 4 through the
words of the own dictionary's definition (its synonyms, or a definition that is a list of them), depth one; an own
sense whose words give an equivalent another source gives is `matched` to it (the proofs of both are kept).  5
(round trip) and 6 (a writing model) need a translator or a model and are added by those levels; 7 (`explanation`)
by a translator.  A corpus without a pack gives no human rung yet (the Words builder's alignment makes the pack).
"""
import collections
import functools
import os
import re
import sqlite3
import sys
import threading
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import glossline                                                # noqa: E402
import pivotrank                                                # noqa: E402
import languages                                                # noqa: E402
import onewriter                                                # noqa: E402
import langstamp                                                # noqa: E402

LEXICON_DIR = os.environ.get("PARSEH_LEXICON_DIR") or os.path.join(ROOT, "lexicon")   # a launcher's copy points it (docs/glossing.md)
# RAISE IT when the shape changes so that the Parseh before would read a lexicon wrong.
LEXICON_FORMAT = 1
# RAISE IT when compiling changes: a word compiled under other rules is compiled again when next asked.
PIVOTRANK = False   # pivotrank's order for a pair through English: off since step 4b2 (written fa-it glosses worse)
PACK_BEHIND = True  # (5) 142 چاشت "morning": within a sense a pair the Words pack alone gives goes behind the sense's
#                     dictionary equivalents; a pack pair that is one of them confirms and reorders as before; a sense
#                     with no dictionary equivalent keeps its pack pair first
DICTIONARY_KINDS = {"bilingual", "en-tables", "definition"}
RULES = 10 + glossline.RULES + pivotrank.RULES  # a0.8.7: 3 English function entries first, 4 the corpus rung, 5 its
# lemma, 6 own rows, 7 a corpus word that is a headword stays itself, 8 a form goes to the lemma the senses hold (came: come, not cum), 9 the whole rule in four steps, 10 a pack-only pair behind the dictionary's; pivotrank's order for a pair reached through English
RULES += 1  # 11 (entext) English as the text: the article's entry first (the: not "For each"), an entry's own table row before a definition's pivot (explain: توضیح دادن), a table's English note cut
RULES += 1  # 12 (entext) English as the text: a definition's grammar term is no meaning (would: not Modalverb), nor a table's example left in a row
RULES += 1  # 13 (entext) English as the text: a sense naming another word (they: "The, those.") after own rows,
#                           a register's own row (us: "colloquial: me") after the plain ones
RULES += 1  # 14 (entext) Chinese as the gloss: the English tables' Simplified rows, never the Traditional twins
ZH_SIMPLIFIED = True
RULES += 1  # 15 (entext) English as the text: a slang, vulgar or obsolete sense never first while a plain one has an
#                           equivalent (jerk: not جلق زدن)
EN_PLAIN_FIRST = True
RULES += 1  # 16 (entext) English as the text: no affix (-er, -ar/-ir, ـتر), label (conditional tense, modal) or example
#                           sentence is an equivalent, from a table's row or a definition's pivot
EN_EQUIV_CLEAN = True
RULES += 1  # 17 (entext) English as the text: a sense its definition's items give nothing is pivoted through the
#                           definition's head word (jerk "A sudden movement." -> movement: حرکت)
EN_PIVOT_HEAD = False   # off (the coordinator, 12-24): on only for the kind the readers find better
RULES += 1  # 18 (entext) English as the text: a "to X" item whose X has no verb entry takes the table whose heading
#                           begins with a verb (attach "to vest" -> verleihen, never vest's Unterhemd)
EN_PIVOT_VERB_TABLE = True
RULES += 1  # 19 (entext) English as the text: an English preposition alone is no equivalent of a sense of a word
#                           that is none (our "Of, from, or belonging to us" -> de, von: eval-c en-fr 146)
EN_PREP_ITEM = True
_EN_PREPS = frozenset("of from to in on at by with for into onto upon about over under after before through "
                      "toward towards against among between without within".split())
RULES += 1  # 20 (db-zh) Chinese: a simplified word's traditional pages with its own (lookup.twin_entries: 后, 里, 仅)
# ENGLISH AS THE TEXT (lane entext, a0.8.7; en-AS-THE-TEXT.md G3), each a switch of the `code == "en"` branches only
EN_ARTICLE_FIRST = True     # (a) the, a, an: the article's entry before the preposition's ("the": "For each; per.")
EN_OWN_ROWS_FIRST = True    # (b) within a sense, a row of the entry's own translation table (also one the dump left at
#                             line -1) before a learner's word reached through a definition's words (explain: توضیح
#                             دادن before مانیفست, the noun "manifest"'s); within an entry, the senses holding such a
#                             row before those its definitions' words alone reach (go: رفتن, not حرکت کردن)
EN_GRAMMAR_TERM = True      # (d) a definition's item that only names a grammatical category ("a modal verb, the
#                             subjunctive of will": Modalverb) is not pivoted; a row of the entry's own table that is
#                             the table's example (ob der Bus diesmal zu spät käme., In the winters) is no equivalent
EN_NOTE_CUT = True          # (c) a row's English note is no equivalent ("را for definite direct object": را), until
#                             en.db is built again by the dict lane's getdict, which cuts the note itself

# The order of trust (the brief's C): an equivalent's `trust` is the best of its proofs.
TRUST = {"human": 1, "corpus": 2, "en-tables": 3, "bilingual": 4, "definition": 5, "roundtrip": 6, "model": 7,
         "written": 8}
# Trust 8: a written entry (lib/written.py, the pair's own switch): an LLM's entry, below every source, marked "written"
# in every count; glossing._written_first says when it is the word's meaning over a source's.
# Trust 7 is the translator's rendering of a definition: an `explanation`, never an equivalent.
KINDS = ("word", "idiom", "compound-verb", "split-verb", "phrase", "proverb")
ORIGINS = ("own", "bilingual", "en", "pack", "corpus", "written")

SCHEMA = """
PRAGMA journal_mode = WAL;
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
-- A WORD OR A UNIT, by its folded headword.  `parts`: a unit's folded lemmas joined by one space ('' for a word).
-- `compiled`: the sources' stamp it was compiled with (meta 'sources'), '' while only named.
CREATE TABLE head (
  id       INTEGER PRIMARY KEY,
  text     TEXT NOT NULL,
  folded   TEXT NOT NULL,
  kind     TEXT NOT NULL DEFAULT 'word',
  pos      TEXT NOT NULL DEFAULT '',
  parts    TEXT NOT NULL DEFAULT '',
  compiled TEXT NOT NULL DEFAULT ''
);
CREATE INDEX head_ix ON head(folded);
CREATE INDEX head_parts_ix ON head(parts) WHERE parts != '';
-- A SENSE, from the language's own dictionary or the bilingual one (or a pack's earned meaning).  `entry`, `line`:
-- where in that dictionary.  `gov`: what it governs.  `seen`: corpus sentences put with it; `share` its share of them.
CREATE TABLE sense (
  id         INTEGER PRIMARY KEY,
  head_id    INTEGER NOT NULL,
  n          INTEGER NOT NULL,
  origin     TEXT NOT NULL,
  entry      TEXT NOT NULL DEFAULT '',
  line       INTEGER NOT NULL DEFAULT -1,
  pos        TEXT NOT NULL DEFAULT '',
  definition TEXT NOT NULL DEFAULT '',
  labels     TEXT NOT NULL DEFAULT '',
  gov        TEXT NOT NULL DEFAULT '',
  seen       INTEGER NOT NULL DEFAULT 0,
  share      REAL NOT NULL DEFAULT 0
);
CREATE INDEX sense_ix ON sense(head_id);
CREATE TABLE example (sense_id INTEGER NOT NULL, text TEXT NOT NULL, trans TEXT NOT NULL DEFAULT '');
CREATE INDEX example_ix ON example(sense_id);
CREATE TABLE synonym (sense_id INTEGER NOT NULL, word TEXT NOT NULL);
CREATE INDEX synonym_ix ON synonym(sense_id);
-- AN EQUIVALENT in the learner's language.  `trust`: the best of its proofs (TRUST); `agree`: how many kinds gave it.
CREATE TABLE equivalent (
  id       INTEGER PRIMARY KEY,
  sense_id INTEGER NOT NULL,
  text     TEXT NOT NULL,
  rank     INTEGER NOT NULL,
  trust    INTEGER NOT NULL,
  agree    INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX equivalent_ix ON equivalent(sense_id);
-- EVERY SOURCE THAT GAVE AN EQUIVALENT: kind (TRUST's keys), ref (a corpus sentence id, an English entry and line,
-- a dictionary entry, a provider), count (sentences, rows), score (an alignment's or a model's, where one).
CREATE TABLE proof (
  equivalent_id INTEGER NOT NULL,
  kind          TEXT NOT NULL,
  ref           TEXT NOT NULL DEFAULT '',
  count         INTEGER NOT NULL DEFAULT 1,
  score         REAL
);
CREATE INDEX proof_ix ON proof(equivalent_id);
CREATE TABLE explanation (sense_id INTEGER NOT NULL, text TEXT NOT NULL, provider TEXT NOT NULL);
CREATE INDEX explanation_ix ON explanation(sense_id);
-- WHICH MEANING BESIDE WHICH NEIGHBOUR, counted from the aligned corpora.
CREATE TABLE neighbour (sense_id INTEGER NOT NULL, folded TEXT NOT NULL, count INTEGER NOT NULL);
CREATE INDEX neighbour_ix ON neighbour(folded);
-- a head by its text (once per word compiled) and a sense's neighbours (once per sense read): CORE-ORDER 26
CREATE INDEX IF NOT EXISTS head_text_ix ON head(text);
CREATE INDEX IF NOT EXISTS neighbour_sense_ix ON neighbour(sense_id);
"""




# ------------------------------------------------------------------ where, and the sources
def path_for(code, gloss):
    """lexicon/<key>-<gloss>.db: a variety (ar.egy) has its own, as its dictionary does."""
    L = languages.get_or_default(code)
    G = languages.gloss_or_default(gloss)
    return os.path.join(LEXICON_DIR, "%s-%s.db" % (L.key, G.code))


def _stamp(path):
    try:
        st = os.stat(path)
        return "%d:%d" % (st.st_mtime_ns, st.st_size)
    except OSError:
        return ""


def _pack_path(code, gloss):
    import wordpack
    p = wordpack.path_for(code, gloss)
    return p if os.path.isfile(p) else None


CODE_DIR = os.path.dirname(os.path.abspath(__file__))
_IMPORT = re.compile(r"^\s*(?:import\s+([\w, ]+)|from\s+(\w+)\s+import)", re.M)


def compile_code():
    """The files whose code compiles a word: this one and every lib module it imports (read from its own text, one
    level), sorted.  A change to any of them changes sources_stamp, so no number needs raising by hand (RULES stays,
    for the switches' sake): over-cautious (a change to a part that does not compile recompiles too) but never late."""
    with open(os.path.join(CODE_DIR, "glosslexicon.py"), encoding="utf-8") as f:
        text = f.read()
    names = set()
    for many, one in _IMPORT.findall(text):
        for n in (many.split(",") if many else [one]):
            n = n.strip().split(" ")[0]
            if n and os.path.isfile(os.path.join(CODE_DIR, n + ".py")):
                names.add(n + ".py")
    names.add("glosslexicon.py")
    return sorted(names)


def _code_of(raw):
    """A module's CODE, without its words: the parsed tree with every docstring taken out, positions left out, so a
    comment, a docstring, a blank line or a Windows line end changes nothing (dictdoor, 12-26: a comment in
    lib/written.py's head offered every stored sentence "Gloss again").  A file that does not parse: its bytes."""
    import ast
    try:
        tree = ast.parse(raw.replace(b"\r\n", b"\n"))
    except (SyntaxError, ValueError):
        return raw.replace(b"\r\n", b"\n")
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if (isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and body
                and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant)
                and isinstance(body[0].value.value, str)):
            node.body = body[1:] or [ast.Pass()]
    return ast.dump(tree, include_attributes=False).encode()


@functools.lru_cache(maxsize=None)
def _code_digest():
    import hashlib
    h = hashlib.sha1()
    for f in compile_code():
        h.update(f.encode() + b"\0")
        with open(os.path.join(CODE_DIR, f), "rb") as fh:
            h.update(_code_of(fh.read()) + b"\0")
    return h.hexdigest()[:16]


def sources_stamp(code, gloss):
    """What a word is compiled from, as one string: a word compiled from other files (a dictionary rebuilt, a pack
    made, an own dictionary added) or under other RULES is compiled again when next asked."""
    import lookup
    parts = ["rules=%d" % RULES + ("+pivot" if PIVOTRANK else "") + ("" if PACK_BEHIND else "+packfirst"),
             "code=" + _code_digest(),      # the compile code itself (12-25): a code change compiles again
             "bi=" + _stamp(lookup.path_for(code)), "en=" + _stamp(lookup.path_for("en"))]
    try:
        import owndict
        for x in owndict.installed_sources(languages.get_or_default(code).code):
            k = "%s.%s" % (languages.get_or_default(code).code, x["key"])
            parts.append("own:%s=%s" % (k, _stamp(owndict.path_for(k))))
    except ImportError:
        pass
    # the lookup the own dictionaries are asked by (resolve.new_lookup: the person's choice in Settings, else the
    # language's default), the text's language alone: a changed choice compiles that language's words again
    import resolve
    parts.append("lookup=" + ("new" if resolve.new_lookup(code) else "established"))
    # the language's own data files, the text's and the learner's (lib/langstamp.py: grammar words, lookup rules,
    # letters, pointers ...), without their notes: a file improved compiles that language's words again
    parts.append("data=%s,%s" % (langstamp.digest(code), langstamp.digest(languages.gloss_or_default(gloss).code)))
    pk = _pack_path(code, gloss)
    parts.append("pack=" + (_stamp(pk) if pk else ""))
    if pk:
        import wordown                  # the person's own glosses beside the pack (a0.8.11), by steps
        step = wordown.votes_step(code, gloss)
        parts += ["own=%d" % step] if step else []
    try:
        import glosscorpus
        parts.append("corpus=" + _stamp(glosscorpus.path_for(code, gloss)))
    except ImportError:
        pass
    try:
        import tableheads           # dict's multiword heads from the English tables: "" while off, the stamp as it was
        th = tableheads.stamp(languages.get_or_default(code).code)
        if th:
            parts.append("tableheads=" + th)
    except ImportError:
        pass
    try:
        import written
        if written.on(languages.get_or_default(code).code, gloss):  # off: the stamp as it was, nothing compiled again
            parts.append("written=" + written.stamp_part(languages.get_or_default(code).code, gloss))
    except ImportError:
        pass
    return ";".join(parts)


# ------------------------------------------------------------------ the store
_LOCK = threading.RLock()
_CONNS = {}
_WRITERS = {}


def _writer(path):
    """The lock of a lexicon's file against another Parseh on this folder (lib/onewriter.py): held while the file is
    made and while a word is written, always inside _LOCK."""
    got = _WRITERS.get(path)
    if got is None:
        got = _WRITERS[path] = onewriter.Lock(os.path.join(os.path.dirname(path), ".%s.lock" % os.path.basename(path)))
    return got


INDEXES = """
CREATE INDEX IF NOT EXISTS head_text_ix ON head(text);
CREATE INDEX IF NOT EXISTS neighbour_sense_ix ON neighbour(sense_id);
"""


def _open(code, gloss):
    """The lexicon's file, made where it is not there: one connection per file, used under _LOCK."""
    path = path_for(code, gloss)
    with _LOCK:
        c = _CONNS.get(path)
        if c is not None and os.path.isfile(path):
            return c
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with _writer(path):
            return _opened(path, code, gloss)


def _opened(path, code, gloss):
    """_open's making and opening of the file, with its lock held."""
    while True:
        new = not os.path.isfile(path)
        c = sqlite3.connect(path, check_same_thread=False)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA synchronous = OFF")       # a cache of the sources: a file lost is compiled again
        if new:
            c.executescript(SCHEMA)
            c.executemany("INSERT INTO meta VALUES (?, ?)",
                          [("format", str(LEXICON_FORMAT)), ("language", languages.get_or_default(code).key),
                           ("gloss", languages.gloss_or_default(gloss).code)])
            c.commit()
        elif (c.execute("SELECT value FROM meta WHERE key = 'format'").fetchone() or ["0"])[0] != str(LEXICON_FORMAT):
            c.close()                   # another shape: made again, it is only a cache of the sources
            os.unlink(path)
            continue
        if not new:                     # a file of before the two indexes gets them once (seconds on a big one)
            c.executescript(INDEXES)
        _CONNS[path] = c
        return c


def close_all():
    with _LOCK:
        for c in _CONNS.values():
            c.close()
        _CONNS.clear()


# ------------------------------------------------------------------ reading the sources
_PAREN = re.compile(r"\([^()]*\)|\[[^\[\]]*\]")
_FORM_OF = re.compile(r"\b(form|spelling|plural|singular|variant|participle|stem|abbreviation|contraction|"
                      r"romanization|transliteration) of\b", re.I)
_STALE = ("obsolete", "archaic", "dated", "historical", "rare")


def short_items(line, n=3):
    """The first equivalents an English (or learner's language) dictionary line gives: "hand (side; part, camp)" ->
    ["hand"]; "to grab, to grip" -> ["to grab", "to grip"].  A line that is a sentence of explanation gives none."""
    t = _PAREN.sub("", line or "").strip()
    if _FORM_OF.search(t):
        return []                       # "plural of X", "unhamzated form of Y": a form, not a meaning
    out = []
    for part in re.split(r"[;,]", t):
        p = re.sub(r"^(e\.g\.|i\.e\.|esp\.|usually|often)\s+", "", part.strip()).strip(".:").strip()
        if not p or len(p.split()) > 4 or any(ch in p for ch in "=\"“”"):
            continue
        if p.lower() not in [o.lower() for o in out]:
            out.append(p)
        if len(out) >= n:
            break
    return out


def _bare_verb(text):
    return text[3:] if text.lower().startswith("to ") else text


_EN_CACHE = {}


def _en_stamp():
    """The English dictionary file's stamp (or None): a cache of its rows is keyed by it, so a dictionary installed,
    updated or rebuilt while the process runs is read again (units' f490f5da, the same class)."""
    import lookup
    try:
        st = os.stat(lookup.path_for("en"))
        return (st.st_mtime_ns, st.st_size, st.st_ino)
    except OSError:
        return None


def _en_rows(word, lang):
    """English entries headed `word` -> their translation rows into `lang`: [(entry, line, heading, word)]."""
    key = (word, lang, _en_stamp())
    if key in _EN_CACHE:
        return _EN_CACHE[key]
    import lookup
    c = lookup._conn("en")
    out = []
    if c is not None:
        try:
            for (eid,) in c.execute("SELECT id FROM entry WHERE headword = ? ORDER BY id", (word,)).fetchall():
                for r in c.execute("SELECT entry_id, line, sense, word, tags FROM translation WHERE entry_id = ? "
                                   "AND lang = ? ORDER BY rowid", (eid, lang)):
                    if lang == "zh" and ZH_SIMPLIFIED and "Traditional-Chinese" in (r[4] or "").split(","):
                        continue    # Parseh's zh teaches the simplified characters: 什么, not 什麼 (RULES 14)
                    # a row with marks of gender and number is its forms ("tuo m tua f tuoi m pl tue")
                    out += [(r[0], r[1], r[2], x) for x in glossline.table_items(r[3])]
        except sqlite3.Error:
            out = []
    if len(_EN_CACHE) > 50000:
        _EN_CACHE.clear()
    _EN_CACHE[key] = out
    return out


def _pivot(item, gloss, hint=""):
    """An English equivalent -> the learner's words for it, by the English dictionary's translation tables: the rows
    under the sense whose heading shares most words with `hint` (the line it came from), else the first table."""
    if gloss == "en":
        return [item]
    rows = _en_rows(_bare_verb(item), gloss) or _en_rows(item, gloss)
    if not rows:
        return []
    if item.lower().startswith("to "):  # "to trust": the verb's tables (fidarsi), never the noun's (fiducia)
        verbs = _verb_entries({r[0] for r in rows})
        if verbs or not EN_PIVOT_VERB_TABLE:
            rows = [r for r in rows if r[0] in verbs] or rows
        else:                           # the verb's table filed under the noun (vest: "confer/give property or
            verbal = _verbal_headings({r[2] for r in rows})     # power"), never "garment worn over a shirt"
            if not verbal and _is_verb(_bare_verb(item)):
                return []                   # a verb with only its noun's table here (attach "to vest": yelek)
            rows = [r for r in rows if r[2] in verbal] or rows
    hw = set(re.findall(r"\w+", (hint or "").lower())) - {item.lower()}
    by = collections.OrderedDict()
    for e, line, heading, w in rows:
        by.setdefault((e, line, heading), []).append(w)
    best = max(by, key=lambda k: (len(hw & set(re.findall(r"\w+", (k[2] or "").lower()))), -list(by).index(k)))
    return by[best][:2]


def _is_verb(word):
    """The English dictionary has a verb headed `word`."""
    import lookup
    c = lookup._conn("en")
    try:
        return c is not None and c.execute("SELECT 1 FROM entry WHERE headword = ? AND pos = 'verb' LIMIT 1",
                                           (word,)).fetchone() is not None
    except sqlite3.Error:
        return False


def _verbal_headings(headings):
    """Of these translation-table headings, those that begin with an English verb no noun shares ("confer/give
    property or power"; not "garment worn over a shirt")."""
    import lookup
    c = lookup._conn("en")
    out = set()
    if c is None:
        return out
    for h in headings:
        m = re.match(r"\s*(?:to\s+)?([A-Za-z]+)", h or "")
        if not m:
            continue
        if (h or "").lower().lstrip().startswith("to "):
            out.add(h)
            continue
        try:
            ps = {r[0] for r in c.execute("SELECT pos FROM entry WHERE headword = ?", (m.group(1).lower(),))}
        except sqlite3.Error:
            ps = set()
        if "verb" in ps and "noun" not in ps:
            out.add(h)
    return out


def _verb_entries(ids):
    """Of these English entries, the verbs'."""
    import lookup
    c = lookup._conn("en")
    if c is None or not ids:
        return set()
    try:
        return {r[0] for r in c.execute("SELECT id FROM entry WHERE pos = 'verb' AND id IN (%s)" %
                                        ",".join("?" * len(ids)), tuple(ids))}
    except sqlite3.Error:
        return set()


def _bilingual_entries(code, text):
    """[(entry id, headword, pos, [(line, tags)])] for the headword `text`, else for the entries `text` is a listed
    form of."""
    import lookup
    c = lookup._conn(code)
    if c is None:
        return []
    rows = c.execute("SELECT id, headword, pos, sense, sense_tags FROM entry WHERE headword = ? ORDER BY id",
                     (text,)).fetchall()
    if not rows or lookup.twin_entries(c, text):      # RULES 20: 后 is 後 "after" too, and before its own "queen"
        ids = [h["entry"] for h in lookup.headwords(code, text)][:4]
        rows = [c.execute("SELECT id, headword, pos, sense, sense_tags FROM entry WHERE id = ?", (i,)).fetchone()
                for i in ids]
    out = []
    for r in rows:
        if r is None:
            continue
        lines = (r["sense"] or "").split("\n")
        tags = (r["sense_tags"] or "").split("\n")
        out.append((r["id"], r["headword"], r["pos"] or "", [(ln, tags[i] if i < len(tags) else "")
                                                             for i, ln in enumerate(lines)]))
    return out


def _explains(code, text, pos, syn):
    """May `syn`, a word of `text`'s own definition that the bilingual dictionary has only as a form of a verb, give the
    head that verb's meaning?  Where the head is a verb (its entry says so, or, giving no part of speech, every bilingual
    entry it is a form of), or ends as `syn` does, two words made alike (برخاسته «ایستاده»: stood up).  Else AN INFLECTED
    VERB IS NO SYNONYM (a0.8.11): Turkish explains an adverb by a converb (nöbetleşe «Değişerek») and an adjective by a
    participle (takılı «Takılmış»), and the verb they belong to (to change, to stumble) is another meaning."""
    if pos == "verb" or text[-1:] == syn[-1:]:
        return True
    if pos:
        return False
    import lookup
    return {h.get("pos") for h in lookup.headwords(code, text)[:4]} == {"verb"}


_LABEL_STOP = {"a", "an", "the", "of", "to", "in", "on", "or", "and", "for", "with", "as", "by", "at", "from", "that",
               "which", "who", "something", "someone", "one", "be", "is", "any", "see", "also"}


def _label_words(t):
    return {x for x in re.findall(r"[a-z]+", (t or "").lower()) if len(x) > 2 and x not in _LABEL_STOP}


def _own_rows(w, entries, G):
    """English as the source: each entry's own translation rows into the learner's language.  A row goes to the
    entry's sense whose definition shares its label's words (the English tables' rung, trust above the definitions'
    words looked up); a row with no such sense is a sense of its own under its label, and a row the dictionary's dump
    could not place under a sense (line -1, "house": casa) one rung lower (the bilingual rung)."""
    for eid, head, _pos, lines in entries:
        mine = [x for x in w.senses if x["origin"] == "bilingual" and x["entry"] == str(eid)]
        for _e, line, label, word in [r for r in _en_rows(head, G) if r[0] == eid]:
            word = _note_cut(word) if EN_NOTE_CUT else word
            word = _bracket_cut(word)
            if not word or (EN_GRAMMAR_TERM and _table_example(word)) or (EN_EQUIV_CLEAN and _not_a_word(word, G)):
                continue
            lw = _label_words(label)
            best = max(mine, key=lambda x: len(lw & _label_words(x["definition"])), default=None)
            if best is not None and lw & _label_words(best["definition"]):
                s = best
            else:
                s = w.sense("en", eid, line if line is not None and line >= 0 else -1, definition=label or head)
            w.give(s, word, "en-tables" if line is not None and line >= 0 else "bilingual",
                   "en:%s:%s %s" % (eid, line, head))


_LATIN_WORD = re.compile(r"[A-Za-z\u00c0-\u024f]+")
_NOT_LATIN = re.compile(r"[^\W\d_A-Za-z\u00c0-\u024f]")


def _note_cut(word):
    """A table row of a language not written in Latin letters without the table's English note (را for definite
    direct object: را); '' where nothing of the language is left.  A row in Latin letters stands as it is."""
    if not _NOT_LATIN.search(word or ""):
        return word
    return re.sub(r"\s+", " ", _LATIN_WORD.sub(" ", word)).strip(" ,;:()")


# the names of a grammatical category that are never an ordinary meaning ("a modal verb", "auxiliary verb", "the
# subjunctive of will"); "form", "tense", "mood", "article", "particle", "marker" are left out: each is also a meaning
_GRAMMAR_TERMS = frozenset(("modal", "subjunctive", "infinitive", "participle", "copula", "indicative",
                            "preposition", "pronoun", "determiner"))
_TERM_GLUE = frozenset(("a", "an", "the", "of", "to", "used", "as", "verb", "verbs"))


def _grammar_term(item):
    """A definition's item that names a grammatical category, not a meaning: its words a category's name, glue, and
    at most one other word after it ("the subjunctive of will").  "auxiliary verb" is one; "an auxiliary" (a helper,
    assistant: unterstützend) is a meaning."""
    ws = re.findall(r"[a-z]+", (item or "").lower())
    if "auxiliary" in ws and ("verb" in ws or "verbs" in ws):
        ws = ["modal" if x == "auxiliary" else x for x in ws]
    terms = [i for i, x in enumerate(ws) if x in _GRAMMAR_TERMS]
    rest = [i for i, x in enumerate(ws) if x not in _GRAMMAR_TERMS and x not in _TERM_GLUE]
    return bool(terms) and len(rest) <= 1 and (not rest or terms[0] < rest[0])


def _table_example(word):
    """A row of an English entry's table that is the table's example, not a word: a sentence (three words or more
    ending in a full stop: "er sei sofort wieder da.") or English left in it (the English "the" among its words).
    An interjection's "hallo!", "kahretsin!" and an abbreviation's "Dr." stay words."""
    w = (word or "").strip()
    return (bool(re.search(r"[.。]$", w)) and len(w.split()) >= 3) or "the" in w.casefold().split()


_AFFIX = re.compile(r"^[-\u0640]\S*$|^\S*[-\u0640]$")     # one token: -er, ـتر, Sonder-; -ar/-ir by its parts
_FRAME = re.compile(r"\.\.\.|\u2026+")
_NOTE_LETTERS = frozenset(("m", "f", "n", "pl", "sg"))
_LABEL_TERMS = frozenset(("modal", "conditional", "tense", "subjunctive", "auxiliary", "infinitive", "particle",
                          "marker", "suffix", "prefix", "participle", "gerund", "imperative", "preterite",
                          "imperfect", "copula", "indicative", "mood", "aspect"))
_LABEL_GLUE = frozenset(("future", "past", "present", "perfect", "form", "case", "verb", "verbs", "the", "a", "of",
                         "used", "as", "with", "for", "simple", "continuous", "progressive"))


def _bracket_cut(eq):
    """An English note in brackets cut off the words (caer bien [with le and a]: caer bien)."""
    return re.sub(r"\s*\[[^\[\]]*\]", "", eq or "").strip() if EN_EQUIV_CLEAN else eq


def _not_a_word(eq, gloss=""):
    """English as the text (RULES 16; diag-d S-equiv-clean): an equivalent that is no word of the learner's -- an
    affix (-er, -ster, -ar/-ir, ـتر, am ...-sten), a frame round one short piece (...の, 越……越……; a frame of
    words, از ... خوش... آمدن, stays), the forms with their genders (ton m ta f tes), a grammar label in English
    (conditional tense, modal), or an example (e.g. ..., ¿…, “…”, as in …, seven words or more, five
    beginning with a capital (not in German, which writes its nouns so), three ending in a full stop)."""
    t = (eq or "").strip()
    if not t or "e.g." in t or all(_AFFIX.match(x) for x in t.split("/")) or \
            re.fullmatch(r"\S+\s+\.\.\.[-\u0640]\S*", t):         # am ...-sten
        return bool(t)
    if _FRAME.search(t):                # 越……越……, ...の: what stands beside the dots is one short piece
        rest = _FRAME.sub(" ", t).split()
        return len(rest) <= 1 and len("".join(rest)) <= 2
    ws = t.casefold().split()
    if len(ws) > 1 and set(ws) & _NOTE_LETTERS and all(_LATIN_WORD.fullmatch(x) for x in ws):
        return True                     # ton m ta f tes: the forms with their genders, a note
    if ws and all(_LATIN_WORD.fullmatch(x) for x in ws) and set(ws) & _LABEL_TERMS and \
            set(ws) <= _LABEL_TERMS | _LABEL_GLUE:
        return True
    ws = [x for x in ws if x not in "/|"]
    capital = len(ws) >= 5 and t[:1].isupper() and gloss != "de"      # German writes its nouns so
    return len(ws) >= 7 or capital or t[:1] in "\u00bf\u00a1" and len(ws) >= 3 or bool(re.search(r"[\u201c\u201d]|\bas in\b", t)) or \
        _table_example(t)


def _own_senses_first(w):
    """English as the text: within each entry, its senses that hold a row of the entry's own translation table before
    those its definitions' words alone reach (go: the table's رفتن, not حرکت کردن through "move"); the entries keep
    their order, and so do the senses on each side."""
    order = []
    for s in w.senses:
        if s["entry"] not in order:
            order.append(s["entry"])
    rank = lambda s: (0 if not _register_row(s) else 1) if any(_own_row(p) for x in s["eq"].values()
                                                               for p in x["proof"]) else 2
    w.senses = [s for e in order for r in (0, 1, 2) for s in w.senses if s["entry"] == e and rank(s) == r]
    if EN_POINTER_LAST:     # they: "The, those." (det) -> el via the; he: "They; he or she" -> elle via they
        own = [any(_own_row(p) for x in s["eq"].values() for p in x["proof"]) for s in w.senses]
        if any(own):
            first = own.index(True)
            late = [s for k, s in enumerate(w.senses[:first]) if _pointer(s.get("definition") or "")]
            w.senses = [s for s in w.senses[:first] if s not in late] + [w.senses[first]] + late + \
                w.senses[first + 1:]


_LIGHT_EN = frozenset("be become cause do get give go have let make perform put set take come keep".split())
_HEAD_STOP = frozenset("one thing something anything someone anyone person people act state quality kind type sort "
                       "piece part way instance form manner amount number group lot use means".split())
_HEAD_CUT = re.compile(r",\s*(especially|typically|esp\.|or|and|as|such|an?|the)\b|[;.:(]|\s(of|that|which|who|"
                       r"whom|whose|with|in|for|from|by|on|at|to|into|used|when|where|without|while|than|like|"
                       r"through|after|before|over|under)\s", re.I)


def _definition_head(line, pos):
    """English as the text (RULES 17): a definition's head word, for a sense its items give nothing -- a verb's the
    verb after "To" (To pull toward without touching: pull), never a light verb (To make a sudden movement); a noun's
    the last word before the first modifier after it (A sudden, often uncontrolled movement, especially ...:
    movement; A heavy blow, a punch: blow) -> the word or None."""
    t = _PAREN.sub(" ", line or "").strip()
    if _FORM_OF.search(t) or re.search(r"\b(past|present|plural|singular|tense|comparative|superlative)\b", t, re.I):
        return None                     # "Plural of year.": a form, never «ساعت»
    if pos == "verb":
        m = re.match(r"\s*to\s+([a-z]+)\b", t, re.I)
        v = m.group(1).casefold() if m else ""
        return v if v and v not in _LIGHT_EN else None
    if pos != "noun":
        return None
    m = _HEAD_CUT.search(t)
    t = t[:m.start()] if m else t       # a comma ends the noun only before an article (", a punch")
    ws = [x.casefold() for x in re.findall(r"[A-Za-z]+", t)]
    while ws and ws[0] in ("a", "an", "the", "any", "some"):
        ws = ws[1:]
    if not ws or ws[0] in _HEAD_STOP or ws[-1] in _HEAD_STOP or ws[0].startswith(("any", "some", "every", "no")):
        return None                     # Anything produced by ..., An act of ...: no head of its own
    return ws[-1]


_UNFIT = frozenset(("vulgar", "offensive", "derogatory", "slur", "slang", "obsolete", "archaic"))


def _unfit(s):
    """A sense the dictionary labels slang, vulgar, offensive or obsolete (jerk: "To masturbate.", US,slang,vulgar)."""
    return bool({t.strip().casefold() for t in (s.get("labels") or "").split(",")} & _UNFIT)


def _head_behind(w):
    """English as the text (RULES 17): a sense whose only equivalents came through its definition's head word goes
    behind every sense with one of its own: the first meaning never comes by a head word."""
    by_head = lambda s: s["eq"] and all(p[0] == "definition" and str(p[1]).startswith("head:")
                                        for e in s["eq"].values() for p in e["proof"])
    if any(s["eq"] and not by_head(s) for s in w.senses):
        w.senses = [s for s in w.senses if not by_head(s)] + [s for s in w.senses if by_head(s)]


def _plain_first(w):
    """English as the text (RULES 15): the senses labelled slang, vulgar, offensive or obsolete go after every other,
    in their order, while a plain sense has an equivalent: a learner never gets جلق زدن first for "jerk"."""
    if any(s["eq"] and not _unfit(s) for s in w.senses):
        w.senses = [s for s in w.senses if not _unfit(s)] + [s for s in w.senses if _unfit(s)]


EN_POINTER_LAST = True
_POINTER_WORDS = frozenset("the a an this that these those its their his her my your our they he she it we you i "
                           "them him me us there here".split())


_REGISTER = re.compile(r"^\s*(colloquial|informal|slang|dialect(al)?|archaic|obsolete|nonstandard|rare|regional|"
                       r"vulgar|dated|humorous)\b", re.I)


def _register_row(s):
    """An own row whose label begins with a register (us: "colloquial: me" -> mich, before 'objective case of "we"'
    -> uns): after the entry's plain rows (RULES 13)."""
    return bool(_REGISTER.match(s.get("definition") or ""))


def _pointer(definition):
    """A definition that is another word's name ("The, those.", "Its.", "They; he or she ..."): its senses are that
    word's table, never the first meaning of the head while the head's own table has a row."""
    head = re.split(r"[;,.(]", definition.strip(), maxsplit=1)[0].strip().casefold()
    return head in _POINTER_WORDS


def _own_row(proof):
    """A proof that is a row of the entry's own translation table (`_own_rows`), not a definition's word pivoted."""
    return proof[0] in ("en-tables", "bilingual") and str(proof[1] or "").startswith("en:") and " via " not in proof[1]



GENDER_SHARE = 0.8      # a gender is the word's where at least this share of its gendered rows name it


def gender(gloss, word, english=None):
    """English as the text: the gender a word of the learner's language has, by English Wiktionary's translation
    tables (en.db's rows into `gloss` that spell it, tagged masculine / feminine / neuter) -> "m", "f", "n", or None
    where no row tags it or the rows disagree (a gender is never guessed).  The rows of `english`, the English word
    it stands for, first (book: le livre; pound: la livre), then every row that spells it."""
    return _gender(gloss, word, english, _en_stamp())


gender.cache_clear = lambda: _gender.cache_clear()     # callers that empty the cache (the English-text tests)


@functools.lru_cache(maxsize=16384)
def _gender(gloss, word, english, _stamp):
    """gender() for one stamp of en.db."""
    import lookup
    word = (word or "").strip()
    if " " in word:
        word = word.split()[-1] if gloss == "de" else ""     # de: the last word; fr «salle de bain»: none
    if not word:
        return None
    en = lookup._conn("en")
    if en is None:
        return None
    fold = lookup._fold(word, languages.get_or_default(gloss))
    asks = []
    if english:
        asks.append(("SELECT t.tags FROM translation t JOIN entry e ON e.id = t.entry_id WHERE t.lang = ? AND "
                     "t.folded = ? AND e.headword = ? LIMIT 100", (gloss, fold, english)))
    asks.append(("SELECT tags FROM translation WHERE lang = ? AND folded = ? LIMIT 400", (gloss, fold)))
    for sql, args in asks:
        try:
            rows = en.execute(sql, args).fetchall()
        except sqlite3.Error:
            return None
        count = collections.Counter()
        for (tags,) in rows:
            got = {t for t in (tags or "").split(",") if t in ("masculine", "feminine", "neuter")}
            if len(got) == 1:
                count[got.pop()[0]] += 1
        if count:
            best, n = count.most_common(1)[0]
            return best if n >= GENDER_SHARE * sum(count.values()) else None
    return None

def _corpus_lemma(lang, word, pos, held=None):
    """The lemma a word of a translation the collection aligned stands for ("pulled" pull, "came" come), one rule for
    every pair: 1. the word itself or one of its lemmas that the unit's own senses already hold (`held`); 2. else the
    word or a lemma of the source's part of speech, the word itself first (a verb's "waited" is wait); 3. else the
    word where it is a headword (name, good); 4. else the first lemma lookup gives.  A phrase, or a unit with no part
    of speech, stays as it came: the phrase rules inflect an equivalent themselves (never "had pulleded")."""
    w = (word or "").strip()
    if " " in w or not pos:
        return word
    import lookup
    try:
        hs = lookup.headwords(lang, word)
    except Exception:                   # noqa: BLE001  no dictionary of that language
        return word
    self_ = [h for h in hs if h["headword"].casefold() == w.casefold()]
    lemmas = []
    for h in hs:
        if h["headword"].casefold() != w.casefold() and h["headword"] not in lemmas:
            lemmas.append(h["headword"])
    if held is not None:
        for x in [word] + lemmas:
            if held(x):
                return x
    if any((h.get("pos") or "") in pos for h in self_):
        return word
    for h in hs:
        if (h.get("pos") or "") in pos and h["headword"].casefold() != w.casefold():
            return h["headword"]
    if self_:
        return word
    return lemmas[0] if lemmas else word


def _lemmas_in(lang, word):
    """The headwords a word of the learner's language is a form of (mani -> mano), by that language's dictionary."""
    import lookup
    try:
        return [h["headword"] for h in lookup.headwords(lang, word) if h["headword"] != word][:3]
    except Exception:                   # noqa: BLE001  no dictionary of that language: no lemma
        return []


# ------------------------------------------------------------------ compiling one word
def _written_sense(w, L, G, r):
    """One row of the written-senses database as a sense of its own, origin "written", entry "<pair>:<batch>"; `when`
    its gov, the tag its labels, the checked example its example (its `own_sense` names a row of the own dictionary as it
    was built when the entry was written, so no sense of today's is taken for it).  Each meaning an equivalent of proof
    "written", ref "<proof.ref> <check>[:<checker>]" (trust 8)."""
    ex = (r.get("example") or {}).get("text") if isinstance(r.get("example"), dict) else None
    s = w.sense("written", "%s-%s:%s" % (L.key, G, r.get("batch") or ""), r.get("line", -1),
                pos=r.get("pos") or "", labels=r.get("tag") or "", gov=r.get("when") or "",
                examples=[ex] if ex else [],
                kind=r.get("kind") or ("word" if " " not in r["head"].strip() else "phrase"))
    pr = r.get("proof") if isinstance(r.get("proof"), dict) else {}
    ref = pr.get("ref") or "written:%s-%s" % (L.key, G)
    if pr.get("check"):
        ref += " " + pr["check"] + (":" + pr["checker"] if pr["check"] == "mended" and pr.get("checker") else "")
    for m in r["meanings"]:
        w.give(s, m, "written", ref)


class _Word(object):
    """One word's senses and equivalents while it is compiled."""

    def __init__(self):
        self.senses = []                # dicts, in the order they are found

    def sense(self, origin, entry="", line=-1, **kw):
        for s in self.senses:
            if s["origin"] == origin and s["entry"] == str(entry) and s["line"] == line and \
                    origin not in ("pack", "corpus"):
                return s
        s = dict(origin=origin, entry=str(entry), line=line, pos="", definition="", labels="", gov="", seen=0,
                 examples=[], synonyms=[], eq=collections.OrderedDict())
        s.update(kw)
        self.senses.append(s)
        return s

    @staticmethod
    def give(s, text, kind, ref="", count=1, score=None):
        text = (text or "").strip()
        if not text:
            return
        k = _bare_verb(text).casefold()
        e = s["eq"].setdefault(k, {"text": text, "proof": []})
        e["proof"].append((kind, ref, count, score))

    def find(self, text):
        """The senses already holding this equivalent."""
        k = _bare_verb((text or "").strip()).casefold()
        return [s for s in self.senses if k in s["eq"]]


_FUNCTION_POS = ("prep", "postp", "conj", "det", "article", "pron", "particle", "adv")   # in this order, then the rest


def _compile(code, gloss, text):
    L = languages.get_or_default(code)
    G = languages.gloss_or_default(gloss).code
    w = _Word()
    pos_of = {}
    # 3. the bilingual dictionary's own senses (in English: the learner's words through the English tables)
    entries = _bilingual_entries(code, text)
    if L.code == "en" and G != "en" and any((e[2] or "") in _FUNCTION_POS for e in entries):
        # an English word with a function word's entry: those entries first, each kind in the dictionary's order
        # (over: the preposition's sopra, never the adjective's "Hopeless", disperato; that: the conjunction's che).
        # Ordering by the translation rows was measured worse (that: the pronoun's cosa, persona first)
        entries = sorted(entries, key=lambda e: -1 if EN_ARTICLE_FIRST and e[2] == "article" else
                         _FUNCTION_POS.index(e[2]) if (e[2] or "") in _FUNCTION_POS else len(_FUNCTION_POS))
    for eid, head, pos, lines in entries:
        pos_of.setdefault("bi", pos)
        for i, (ln, tags) in enumerate(lines):
            if not ln.strip():
                continue
            r = glossline.read(ln, pos, tags)   # lane dict's reader: equivalents, explanation, parts, form, name
            if r["kind"] == "parts":
                continue                        # "see live, in": the unit is its words', the composition writes it
            s = w.sense("bilingual", eid, i, pos=pos, definition=ln, labels=tags)
            items = list(r["equivalents"])
            for item in items:
                if L.code == "en" and G != "en" and EN_GRAMMAR_TERM and _grammar_term(item):
                    continue                    # "a modal verb": Modalverb is no meaning of "would"
                if L.code == "en" and G != "en" and EN_PREP_ITEM and pos not in ("prep", "postp", "adv") \
                        and _bare_verb(item).casefold() in _EN_PREPS:
                    continue                    # our "Of, from, or belonging to us": de, von are no meaning of it
                for eq in _pivot(item, G, ln):
                    if L.code == "en" and G != "en" and EN_NOTE_CUT:
                        eq = _note_cut(eq)      # "را for definite direct object" through "them"'s table
                    if L.code == "en" and G != "en" and EN_EQUIV_CLEAN:
                        eq = _bracket_cut(eq)
                        if _not_a_word(eq, G):
                            continue
                    w.give(s, eq, "bilingual", "%s:%s:%d%s" % (L.key, eid, i, "" if G == "en" else " via " + item))
            if L.code == "en" and G != "en" and EN_PIVOT_HEAD and not s["eq"] and " " not in text.strip():
                hw = _definition_head(ln, pos)          # "A sudden movement.": nothing by its items, movement;
                #                                         never an idiom's (open the door "To allow access")
                if hw and hw != text.casefold() and hw not in [x.casefold() for x in items]:
                    for eq in _pivot(hw, G, ln):
                        eq = _bracket_cut(eq) if EN_EQUIV_CLEAN else eq
                        if not (EN_EQUIV_CLEAN and _not_a_word(eq, G)):
                            w.give(s, eq, "definition", "head:%s:%s:%d %s" % (L.key, eid, i, hw))
    if L.code == "en" and G != "en":
        _own_rows(w, entries, G)
        if EN_OWN_ROWS_FIRST:
            _own_senses_first(w)
        if EN_PLAIN_FIRST:
            _plain_first(w)
        if EN_PIVOT_HEAD:
            _head_behind(w)
    # 2. the English dictionary's translation tables read backwards, keyed by English sense
    import lookup
    en = lookup._conn("en")
    if en is not None and L.code != "en":
        try:
            rows = en.execute("SELECT t.entry_id, t.line, t.sense, e.headword, e.pos FROM translation t "
                              "JOIN entry e ON e.id = t.entry_id WHERE t.lang = ? AND t.folded = ? "
                              "ORDER BY t.rowid LIMIT 60", (L.code, lookup._fold(text, L))).fetchall()
        except sqlite3.Error:
            rows = []
        for eid, line, heading, ehead, epos in rows:
            eqs = [ehead] if G == "en" else [r[3] for r in _en_rows(ehead, G) if (r[0], r[1]) == (eid, line)][:2]
            ref = "en:%d:%d %s" % (eid, line, ehead)
            for eq in eqs:
                held = w.find(eq) or [x for x in w.senses if x["origin"] == "bilingual"
                                      and ehead.casefold() in [_bare_verb(i).casefold() for i in glossline.read(x["definition"], x["pos"], x["labels"])["equivalents"]]]
                target = held[0] if held else w.sense("en", eid, line, pos=epos or "", definition=heading or ehead)
                w.give(target, eq, "en-tables", ref)
    # 1. human translations: the pack's meanings earned from sentences
    pk = _pack_path(code, gloss)
    if pk:
        import glossunits
        gram = glossunits.grammar_words(L.key)
        try:
            p = sqlite3.connect("file:%s?mode=ro" % pk, uri=True)
            meaning = {(r[0]): (r[1], r[2]) for r in p.execute(
                "SELECT trans, entry, line FROM meaning WHERE key = ?", (text,))}
            import wordown              # and what the person's own books and videos say, in the file beside the pack
            votes, own = wordown.said_of(code, gloss, text)
            for trans, shown, n in p.execute("SELECT trans, shown, n FROM trans WHERE key = ?", (text,)).fetchall():
                n += votes.get(trans, 0)
                if n <= 0:
                    continue
                ent, line = meaning.get(trans, (-1, -1))
                shown = shown or trans
                held = [x for x in w.senses if x["origin"] == "bilingual" and x["entry"] == str(ent)
                        and x["line"] == line] or w.find(shown) or [
                    x for lem in _lemmas_in(G, shown) for x in w.find(lem)]
                s = held[0] if held else w.sense("pack", "", -1, definition=shown)
                w.give(s, shown, "human", "pack:%s" % os.path.basename(pk), n)
                s["seen"] += n
                # which meaning beside which neighbour
                nb = collections.Counter()
                for src, at, ln in p.execute("SELECT src, at, len FROM sent WHERE key = ? AND trans = ? LIMIT 200",
                                             (text, trans)).fetchall() + [x[:3] for x in own if x[3] == trans]:
                    toks = [lookup._fold(t, L) for t in re.findall(r"\w+", src[:at])[-3:] +
                            re.findall(r"\w+", src[at + ln:])[:3]]
                    nb.update(t for t in toks if len(t) > 1 and t not in gram)
                s.setdefault("neighbours", collections.Counter()).update(nb)
            p.close()
        except sqlite3.Error:
            pass
    # 1b. the pair's sentence collection: each lemma's aligned equivalents, those it earned (dict's L2)
    try:
        import glosscorpus
        got = glosscorpus.details(code, gloss, text)
    except ImportError:
        got = None
    src_pos = {(p or "").split()[0] for _e, _h, p, _l in entries if p}
    for e in [x for x in (got or {}).get("equivalents") or () if x["earned"]]:
        said = _corpus_lemma(G, e["text"], src_pos, held=lambda t: bool(w.find(t)))     # (never `text`: the head)
        held = w.find(said) or [x for lem in _lemmas_in(G, said) for x in w.find(lem)]
        s = held[0] if held else w.sense("corpus", "", -1, definition=said)
        w.give(s, said, "corpus", "corpus:%s-%s" % (L.key, G), e["count"], e["share"])
        s["seen"] += e["count"]
    # the language's own dictionary: its senses, and their equivalents through the definition's words (depth one)
    try:
        import owndict
        # never quoted=True: a source whose licence forbids derivatives ("derive": false, zh.moe) is left out by
        # owndict.entries itself, and gives the lexicon nothing (no sense, no equivalent, nothing stored)
        own = owndict.entries(L.code, text, via_forms=False) if owndict.available(L.code) else []
    except ImportError:
        own = []
    for e in own:
        for sn in e.get("senses") or ():
            s = w.sense("own", e["id"], sn["n"], pos=e.get("pos") or "", definition=sn.get("definition") or "",
                        labels=",".join(sn.get("labels") or ()), gov=sn.get("gov") or "",
                        examples=list(sn.get("examples") or ())[:3], synonyms=list(sn.get("synonyms") or ())[:8],
                        headword=e.get("headword") or text, kind=e.get("kind") or "word")
            words = list(s["synonyms"])
            words += [x for x in glossline.synonyms(s["definition"], L.code) if x not in words]
            for syn in words[:8]:
                if syn == text:
                    continue
                for _eid, _h, _p, lines in _bilingual_entries(code, syn)[:1]:
                    if _p == "verb" and _h != syn and not _explains(code, text, s["pos"], syn):
                        continue
                    live = [(ln, tg) for ln, tg in lines if ln.strip() and not any(t in tg for t in _STALE)]
                    ln0, tg0 = live[0] if live else ("", "")
                    for item in glossline.read(ln0, _p, tg0, n=2)["equivalents"]:
                        for eq in _pivot(item, G, ln0):
                            w.give(s, eq, "definition", "syn:%s" % syn)
    # a written entry (lib/written.py): beside the sources' senses, last, trust 8 (under a test's override with
    # BESIDE_SOURCES off: only where no source gave the word English)
    try:
        import written
        beside = written.beside(L.code, G)
    except ImportError:
        written, beside = None, False
    if written is not None and (beside or not any(s["eq"] for s in w.senses)):
        rows = written.entries(L.code, G, text)
        for n, r in enumerate(rows):
            if beside or "kind" in r:
                _written_sense(w, L, G, r)
                continue
            s = w.sense("written", r["head"], n, pos=r.get("pos") or "", labels=r.get("tag") or "",
                        kind="word" if " " not in r["head"].strip() else "phrase")
            for m in r["meanings"]:
                w.give(s, m, "written", "written:%s-%s" % (L.key, G))
    # matched: an own sense whose definition's words give an equivalent another source gives agrees with it
    for s in w.senses:
        if s["origin"] != "own":
            continue
        for k in list(s["eq"]):
            for o in w.senses:
                if o is not s and o["origin"] != "own" and k in o["eq"]:
                    for pr in o["eq"][k]["proof"]:
                        s["eq"][k]["proof"].append((pr[0], "matched " + (pr[1] or ""), pr[2], pr[3]))
                    break
    return w


def _write(c, code, gloss, text, kind, w, stamp):
    L = languages.get_or_default(code)
    import owndict
    folded = owndict.fold(text, L.code)
    parts = " ".join(owndict.fold_words(text, L.code)) if len(text.split()) > 1 else ""
    old = c.execute("SELECT id FROM head WHERE folded = ? AND text = ?", (folded, text)).fetchone()
    if old:
        hid = old[0]
        sids = [r[0] for r in c.execute("SELECT id FROM sense WHERE head_id = ?", (hid,))]
        for t in ("example", "synonym", "explanation", "neighbour"):
            c.executemany("DELETE FROM %s WHERE sense_id = ?" % t, [(x,) for x in sids])
        eids = [r[0] for s in sids for r in c.execute("SELECT id FROM equivalent WHERE sense_id = ?", (s,))]
        c.executemany("DELETE FROM proof WHERE equivalent_id = ?", [(x,) for x in eids])
        c.executemany("DELETE FROM equivalent WHERE sense_id = ?", [(x,) for x in sids])
        c.execute("DELETE FROM sense WHERE head_id = ?", (hid,))
        c.execute("UPDATE head SET kind = ?, parts = ?, compiled = ? WHERE id = ?", (kind, parts, stamp, hid))
    else:
        pos = next((s["pos"] for s in w.senses if s["pos"]), "")
        hid = c.execute("INSERT INTO head (text, folded, kind, pos, parts, compiled) VALUES (?, ?, ?, ?, ?, ?)",
                        (text, folded, kind, pos, parts, stamp)).lastrowid
    total = sum(s["seen"] for s in w.senses) or 0
    for n, s in enumerate(w.senses):
        sid = c.execute("INSERT INTO sense (head_id, n, origin, entry, line, pos, definition, labels, gov, seen, share)"
                        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (hid, n, s["origin"], s["entry"], s["line"], s["pos"], s["definition"], s["labels"],
                         s["gov"], s["seen"], (s["seen"] / total) if total else 0.0)).lastrowid
        c.executemany("INSERT INTO example VALUES (?, ?, '')", [(sid, x) for x in s["examples"]])
        c.executemany("INSERT INTO synonym VALUES (?, ?)", [(sid, x) for x in s["synonyms"]])
        c.executemany("INSERT INTO neighbour VALUES (?, ?, ?)",
                      [(sid, f, k) for f, k in (s.get("neighbours") or collections.Counter()).most_common(40)])
        own_first = EN_OWN_ROWS_FIRST and L.code == "en" and gloss != "en"
        dict_said = PACK_BEHIND and any({p[0] for p in e["proof"]} & DICTIONARY_KINDS for e in s["eq"].values())
        ranked = list(s["eq"].values()) if s.get("ranked") else sorted(s["eq"].values(), key=lambda e: (
            dict_said and {p[0] for p in e["proof"]} == {"human"},     # a pack-only pair behind the dictionary's
            min(TRUST[p[0]] for p in e["proof"]),
            own_first and not any(_own_row(p) for p in e["proof"]),
            -len({p[0] for p in e["proof"]}),
            -sum(p[2] for p in e["proof"])))
        for r, e in enumerate(ranked):
            eid = c.execute("INSERT INTO equivalent (sense_id, text, rank, trust, agree) VALUES (?, ?, ?, ?, ?)",
                            (sid, e["text"], r, min(TRUST[p[0]] for p in e["proof"]),
                             len({p[0] for p in e["proof"]}))).lastrowid
            c.executemany("INSERT INTO proof VALUES (?, ?, ?, ?, ?)", [(eid,) + tuple(p) for p in e["proof"]])
    return hid


# ------------------------------------------------------------------ the doors
def compile_words(code, gloss, lemmas, variety=None, say=None, cancel=None, force=False):
    """Compile these words and units (headwords, or (headword, kind) pairs) that are not compiled under the present
    sources and RULES.  `say(done, total)` reports progress; `cancel()` true stops between two words, keeping those
    done.  -> how many were compiled."""
    key = "%s.%s" % (code, variety) if variety else code
    c = _open(key, gloss)
    stamp = sources_stamp(key, gloss)
    items = []
    for x in lemmas:
        t, k = (x if isinstance(x, tuple) else (x, None))
        t = unicodedata.normalize("NFC", (t or "").strip())
        if t and (t, k) not in items:
            items.append((t, k))
    done = 0
    for i, (t, k) in enumerate(items):
        if cancel is not None and cancel():
            break
        with _LOCK:
            row = c.execute("SELECT compiled, kind FROM head WHERE text = ?", (t,)).fetchone()
            if row and row[0] == stamp and not force:
                continue
        w = _compile(key, gloss, t)
        if PIVOTRANK:
            w = pivotrank.order(key, gloss, t, w)
        kind = k or (row[1] if row else None) or next(
            (s.get("kind") for s in w.senses if s.get("kind") and s["origin"] == "own"),
            "word" if len(t.split()) == 1 else "phrase")
        with _LOCK, _writer(path_for(key, gloss)):
            _write(c, key, gloss, t, kind if kind in KINDS else "phrase", w, stamp)
            c.commit()
        done += 1
        if say is not None:
            say(i + 1, len(items))
    return done


def _sense_dict(c, r):
    s = dict(r)
    sid = s["id"]
    s["examples"] = [x[0] for x in c.execute("SELECT text FROM example WHERE sense_id = ?", (sid,))]
    s["synonyms"] = [x[0] for x in c.execute("SELECT word FROM synonym WHERE sense_id = ?", (sid,))]
    s["explanation"] = [dict(x) for x in c.execute("SELECT text, provider FROM explanation WHERE sense_id = ?", (sid,))]
    s["neighbours"] = {x[0]: x[1] for x in c.execute("SELECT folded, count FROM neighbour WHERE sense_id = ?", (sid,))}
    s["equivalents"] = []
    for e in c.execute("SELECT * FROM equivalent WHERE sense_id = ? ORDER BY rank", (sid,)).fetchall():
        e = dict(e)
        e["proof"] = [dict(p) for p in c.execute("SELECT kind, ref, count, score FROM proof WHERE equivalent_id = ?",
                                                 (e["id"],))]
        s["equivalents"].append(e)
    return s


def senses(code, gloss, text, variety=None, kind=None):
    """Every sense of a word or unit, compiling it first if needed.  -> [Sense]: a `sense` row as a dict with
    "examples", "synonyms", "neighbours", "equivalents" (each with its "proof" rows) and "explanation"."""
    key = "%s.%s" % (code, variety) if variety else code
    text = unicodedata.normalize("NFC", (text or "").strip())
    if not text:
        return []
    compile_words(code, gloss, [(text, kind)], variety=variety)
    c = _open(key, gloss)
    with _LOCK:
        h = c.execute("SELECT id FROM head WHERE text = ?", (text,)).fetchone()
        if not h:
            return []
        out = [_sense_dict(c, r) for r in c.execute("SELECT * FROM sense WHERE head_id = ? ORDER BY n", (h[0],))]
    for s in out:
        # WHICH DICTIONARY a sense came from, for its credit (dict_credit): the bilingual one read for this language
        # (dict/<key>.db, a variety's own where it has one), the English tables' (dict/en.db); not stored, so a
        # lexicon compiled before it needs nothing
        d = _SENSE_DICT.get(s.get("origin"))
        if d is not None:
            s["dict"] = d or key
    return out


_SENSE_DICT = {"bilingual": "", "en": "en"}     # "": the language's own bilingual dictionary

# a bilingual dictionary's home by its meta "source", for a dictionary built before its meta said "home":
# (the prefix its url has, the page a person reads).  Kaikki lists each language's file on the language's own page,
# the folder its url names (https://kaikki.org/dictionary/Persian/ for .../Persian/kaikki.org-dictionary-Persian.jsonl)
DICT_HOME_BY_SOURCE = {
    "Wiktionary, extracted by kaikki.org (wiktextract)": ("https://kaikki.org/dictionary/", "https://kaikki.org/dictionary/"),
}


def dict_credit(code):
    """THE CREDIT OF A BILINGUAL DICTIONARY (dict/<code>.db, "fa", "ar.egy", "en"), in owndict.credit's shape, from the
    file's own meta: {"key", "name" (its source), "home" (its url), "licence"}, empty fields left out; None where no
    such dictionary is here.  A book or bundle that quotes a sense whose "dict" names it says whose text it is."""
    import lookup
    if not code:
        return None
    path = lookup.path_for(code)
    if not os.path.exists(path):
        return None
    try:
        c = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
        try:
            meta = dict(c.execute("SELECT key, value FROM meta").fetchall())
        finally:
            c.close()
    except sqlite3.Error:
        return None
    out = {"key": code, "name": meta.get("source") or code}
    # THE HOME A CREDIT LINKS TO is a page a person reads, never the data file the dictionary was built from (the
    # meta's url, kaikki's .jsonl of hundreds of MB: a tap would start its download): the meta's own "home" where
    # the builder wrote one, else the table by source below for the dictionaries already built on people's
    # computers (not rebuilt for this), else none
    home = meta.get("home") or ""
    if not home:
        page = DICT_HOME_BY_SOURCE.get(meta.get("source") or "")
        if page and (meta.get("url") or "").startswith(page[0]):
            home = meta["url"][:len(meta["url"]) - len(meta["url"].rsplit("/", 1)[-1])]
            home = home if home.startswith(page[1]) else page[1]
    if home:
        out["home"] = home
    if meta.get("licence"):
        out["licence"] = meta["licence"]
    return out


EARNING_BANDS = 5          # the frequency bands the earning's questions are drawn across
EARNING_SEED = 8701        # a fixed draw: the same questions each time on the same pack


def _band_rank(code, keys_counts):
    """The keys from the commonest to the rarest: by the language's installed frequency list where it has them (a
    word not in it after those that are), else by how many of the pack's sentences hold them."""
    rank = {}
    try:
        import getfreq
        with open(getfreq.path_for(code), encoding="utf-8") as f:
            for i, line in enumerate(f):
                rank.setdefault(line.strip().split(" ")[0], i)
    except Exception:          # noqa: BLE001  no list: the pack's counts
        rank = {}
    big = 10 ** 9
    return sorted(keys_counts, key=lambda kc: (rank.get(kc[0], big) if rank else 0, -kc[1], kc[0]))


def earning_items(code, gloss, n):
    """Up to `n` questions whose answer the lexicon knows: a pack sentence whose human translation used exactly one of
    a word's equivalents, and that equivalent is held by one sense only.  The words are drawn across EARNING_BANDS
    bands of frequency in turn, one question a word, by a fixed seed (in id order the commonest words came first,
    whose first sense is right most of the time, and a pick could never be earned).  -> [{"job": "pick",
    "sentence", "span", "options", "answer"}]."""
    import random
    pk = _pack_path(code, gloss)
    if not pk:
        return []
    out = []
    p = sqlite3.connect("file:%s?mode=ro" % pk, uri=True)
    try:
        kc = p.execute("SELECT key, count(*) FROM sent WHERE trans != '' GROUP BY key").fetchall()
        ordered = _band_rank(code, kc)
        size = max(1, -(-len(ordered) // EARNING_BANDS))
        bands = [[k for k, _ in ordered[i:i + size]] for i in range(0, len(ordered), size)]
        rnd = random.Random(EARNING_SEED)
        for b in bands:
            rnd.shuffle(b)
        tried, b = 0, 0
        while len(out) < n and any(bands) and tried < n * 20:
            band = bands[b % len(bands)]
            b += 1
            if not band:
                continue
            key = band.pop()
            tried += 1
            ss = senses(code, gloss, key)
            options = []
            for s in ss:
                if s["equivalents"]:
                    options.append({"equivalent": s["equivalents"][0]["text"], "definition": s["definition"]})
            texts = [o["equivalent"].casefold() for o in options]
            if len(options) < 2:
                continue
            for trans, src, at, ln in p.execute("SELECT trans, src, at, len FROM sent WHERE key = ? AND trans != '' "
                                                "ORDER BY id", (key,)):
                if texts.count(trans.casefold()) == 1:
                    out.append({"job": "pick", "sentence": src, "span": [at, at + ln], "options": options,
                                "answer": texts.index(trans.casefold())})
                    break
    finally:
        p.close()
    return out
