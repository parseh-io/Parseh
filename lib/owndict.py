# SPDX-License-Identifier: GPL-3.0-or-later
"""THE DICTIONARY IN ITS OWN LANGUAGE (a0.8.7, the local-glossing brief B): a language's words explained in that
language -- senses with their labels, examples and synonyms, the idioms, compound verbs and proverbs with their own
definitions, the pronunciation where it is written -- a kind of reading download of its own (lib/download.py's
interface: plan, build, remove, about), fetched on Settings > Reading help and kept in dict/ beside the bilingual one.

WHY.  The bilingual dictionary (lib/getdict.py: the English Wiktionary) is thin exactly where a learner needs it
most: Persian has 17,651 words there, Turkish 42,452.  The language's own Wiktionary has the senses, the idioms and
the light verbs the bilingual one lacks (دست there has seven senses and nine idioms, in Persian).  It is the
INVENTORY the chooser picks a sense from (lib/glossing, the brief's C and E); this module only fetches it, keeps it
and answers what it holds.  It never writes a gloss and it is never shown as one.

A KIND, WITH A SOURCE PER LANGUAGE, AND MORE THAN ONE ALLOWED.  A language declares its sources in lib/languages.json
(`own_dicts`, a list: Turkish may have KeNet beside its Wiktionary).  Each is one file, dict/<code>.own.<key>.db,
built from one of two forms:
  "kaikki-native"   a ready extract of a non-English edition of Wiktionary by kaikki.org (wiktextract's raw JSONL,
                    gzipped): Turkish, Italian, French, German, Spanish, Japanese, Chinese.  kaikki rebuilds it every
                    week, so it is not pinned by digest (as lib/getdict.py's extracts are not): the digest of what came
                    is written in the file.
  "wikimedia-dump"  an edition kaikki does not extract (Persian, Hindi, Arabic, Catalan): the edition's public dump of
                    pages, read by Parseh's own parser (lib/wikiparse.py) with the edition's recipe
                    (lib/lang/<code>.ownwiki.json).  PINNED: the dated dump, its size and its SHA-256; where Wikimedia
                    no longer serves that date, the newest finished dump is taken, checked against the SHA-1 Wikimedia
                    publishes for it, and its date written in the file.
  "wikidata-lexemes" Wikidata's lexemes (Arabic's second source): the dated dump of every language's lexemes
                    (wikidatawiki/entities/<date>/wikidata-<date>-lexemes.json.bz2, 500 MB), read for the lexemes of
                    the language's item (`language`, Arabic Q13955); pinned and falling back as a Wikimedia dump,
                    against wikidata-<date>-sha1sums.txt.  No per-language extract exists; the query service would
                    need ~40 paged queries for 1.8 million form rows from a live, undated store.

WHAT A FILE HOLDS (the tables; docs/glossing.md says what the glossing reads of them):
  meta     key/value: name, source, licence, url, revision, sha256, built, rules, and the yield counts
  entry    id, word (as written), folded (lib: _fold), pos (UD's word, lower case: noun verb adj adv propn ...),
           kind (word | phrase | idiom | proverb | compound-verb), sound (the written pronunciation, '' where none),
           hint (a partial vowel hint the page gives instead, '' where none), labels (JSON list, the entry's own:
           a field, a register), page (the page it came from)
  sense    id, entry_id, n (the page's order, from 0), gloss (the definition, plain text), labels (JSON list),
           gov (what it governs, where the edition says: Arabic's "يتعدى بالباء"; '' elsewhere)
  example  sense_id, n, text, ref (who wrote it, '' where nobody is named), trans ('' : a translation, where given)
  related  entry_id, sense_id (NULL: the entry's, no one sense), rel (syn | ant | idiom | proverb | compound-verb |
           derived | see), word, folded
  part     folded, entry_id, n -- each word of an entry that is more than one word (its kind is not `word`):
           every unit a word belongs to, found from the word
  form     form, folded, lemma (a headword, as written), tags (JSON list): an inflected form the edition lists
  redirect page, folded, target: a page that only sends to another (فکر کردن -> فکرکردن)
A sense that only says "a form of X" is a form row, not a sense.

THE RULES A FILE IS BUILT BY: OWN_RULES, or its format's FORMAT_RULES if higher, written to meta as `rules`.  Raise it by hand when what is written changes
in a way a reader cannot make up for; a file of lower rules then says so on the page, with Get it again.
"""
import gzip
import hashlib
import io
import contextlib
import contextvars
import json
import os
import re
import sqlite3
import sys
import threading
import time
import unicodedata
import zipfile
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import download                                                # noqa: E402
import languages                                               # noqa: E402
import madeof                                                  # noqa: E402

OWN_RULES = 2
# A FORMAT'S OWN RULES, above OWN_RULES: an edition's dump read by lib/wikiparse.py is 3 since the parser takes the
# definitions it dropped (the audit of 12-25: a heading that is the page's word, the editions' own headings, a
# definition under the pronunciation, a numbered line in a pasted dictionary's section), and 4 since it reads the
# templates inside a line (a0.8.8: سلام's sense ended in "و ، ."); a kaikki file is not reread
FORMAT_RULES = {"wikimedia-dump": 4}


def _cut(text, most):
    """A text no longer than `most`: cut after a whole word, with the mark that says it goes on."""
    return text if len(text) <= most else (text[:most].rsplit(" ", 1)[0].rstrip(" ,;:،؛") + "\u2026")


def rules_for(fmt):
    return max(OWN_RULES, FORMAT_RULES.get(fmt or "", 0))



def recipe_of(code, x):
    """The file of lib/lang an edition of Wiktionary is read by (lib/wikiparse.py); "" for a source with none."""
    return (x.get("recipe") or "%s.ownwiki.json" % code) if x.get("format") == "wikimedia-dump" else ""


KINDS = ("word", "phrase", "idiom", "proverb", "compound-verb")
RELS = ("syn", "ant", "idiom", "proverb", "compound-verb", "derived", "see")
EXAMPLES_PER_SENSE = 3
EXAMPLE_MAX = 240
GLOSS_MAX = 600
_ZW = "\u200c"
_CONNS = threading.local()
_DECLARED = {}


# ---------------------------------------------------------------- what a language declares

def _registry():
    """{code: [source, ...]} from lib/languages.json's `own_dicts` (read here, not through lib/languages.py, whose
    rows keep only the keys it knows)."""
    path = languages.REGISTRY
    try:
        stamp = os.stat(path).st_mtime_ns
    except OSError:
        return {}
    if _DECLARED.get("stamp") != stamp:
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
        _DECLARED.clear()
        _DECLARED["stamp"] = stamp
        _DECLARED["map"] = {c: [dict(x) for x in (row.get("own_dicts") or []) if isinstance(x, dict) and x.get("key")]
                            for c, row in raw.items() if isinstance(row, dict) and not c.startswith("_")}
    return _DECLARED["map"]


def _declared(code):
    return list(_registry().get(code) or [])


# ENGLISH'S OWN DICTIONARY IS ITS BILINGUAL ONE.  Parseh's dictionary of English (dict/en.db, lib/getdict.py) is the
# English Wiktionary's English entries: English words explained in English.  For a learner of English it already is
# the dictionary in its own language, so there is nothing more to fetch: it is read here, in place and read-only, as
# English's source "bilingual".  It has no row of its own on Settings > Reading help (the dictionary's row fetches
# it) and no credit of its own (the dictionary's).  installed() says yes for it: no step of its own to queue.
_BILINGUAL_OWN = {"en": {"key": "bilingual", "name": "English Wiktionary", "format": "bilingual",
                         "what": "English words explained in English: Parseh's dictionary of English itself",
                         "credit": {"by": "Wiktionary contributors, extracted by kaikki.org (wiktextract)",
                                    "home": "https://kaikki.org/dictionary/English/", "licence": "CC BY-SA 4.0"}}}


# THE BILINGUAL DICTIONARY AS A DICTIONARY OF ITS OWN AT THE DOOR (the owner, 2026-12-26: "Yes, show it"; the
# dictdoor lane builds the section, this file and lib/resolve.py the finding).  For every language whose dict/<code>.db
# is installed, and for each of its varieties' files (dict/ar.egy.db), the door may ask for that file as one more
# source after the declared ones: format "bilingual", key "bilingual" (a variety's "bilingual-<variety>"), read as
# English's own is.  ONLY a caller that says bilingual=True gets it (sources, entries, units, starting): every other
# caller -- the glossing, the packs, the units lane -- sees the declared sources exactly as before.  Within such a
# call the flag holds for everything it reaches (_all through _open, resolve's own sources), by a context variable.
_WITH_BILINGUAL = contextvars.ContextVar("owndict_with_bilingual", default=False)


@contextlib.contextmanager
def _bilingual_too(on):
    tok = _WITH_BILINGUAL.set(bool(on) or _WITH_BILINGUAL.get())
    try:
        yield
    finally:
        _WITH_BILINGUAL.reset(tok)


def _bilingual_sources(code):
    """The language's bilingual dictionary, and each of its varieties', as door sources: [] for English (its own is
    _BILINGUAL_OWN already) and for a language with no such file installed."""
    if code in _BILINGUAL_OWN or code not in languages.LANGS:
        return []
    import getdict
    import lookup
    L = languages.LANGS[code]
    out = []
    for key, LV, name in [("bilingual", L, L.name)] + [
            ("bilingual-%s" % v["key"], L.with_variety(v["key"]), v.get("name") or v["key"]) for v in L.varieties]:
        f = code if key == "bilingual" else "%s.%s" % (code, key[len("bilingual-"):])
        if not os.path.isfile(_bilingual_path(f)):
            continue
        try:
            home = getdict.home_for(LV)
        except Exception:        # noqa: BLE001  a credit without its page is still the credit
            home = ""
        out.append({"key": key, "file": f, "format": "bilingual", "name": "English Wiktionary: %s" % name,
                    "what": "%s words explained in English" % name,
                    "credit": {"by": getdict.SOURCE, "home": home, "licence": getdict.LICENCE}})
    return out


# THE WRITTEN DATABASE AS A DICTIONARY OF ITS OWN (lane written-use, the owner 2026-12-26: "words must use the
# database ... it's additional dictionary entries no?"): for every shipped data/written/<code>-<gloss> file, one more
# source, format "written", key "written-<gloss>" (the file is the whole declaration: no list of languages), compiled into this file's schema in memory by
# lib/writtensource.py and credited as what it is (data/written/source.json).  ONLY a caller that says written=True
# gets it -- written=True every file of the language, written="<gloss>" the file of that pair alone -- (sources,
# entries, units, starting, entry of its ids): the Dictionary door, the word panel and Vocabulary,
# the Words door's pack builder.  Every other caller -- the glossing engine above all -- sees the sources exactly as
# before; the engine's own use of the file is lib/written.py's WRITTEN_ENTRIES, a separate switch, off.
# within a call that asks for the written database's own part (entries, starting, units with written=True): every
# other source is left out, so its part is read once, by itself, and the others' as without the flag
_ONLY_WRITTEN = contextvars.ContextVar("owndict_only_written", default=False)


@contextlib.contextmanager
def _written_alone(written=True):
    tok = _ONLY_WRITTEN.set(written or True)
    try:
        yield
    finally:
        _ONLY_WRITTEN.reset(tok)


def _written_sources(code, written=True):
    """The written files' sources of `code`: every gloss's for True, the one pair's for a gloss code."""
    import writtensource
    return writtensource.sources_of(code, written if isinstance(written, str) else None)


def _is_written(x):
    return (x or {}).get("format") == "written"


def _written_name(name):
    """Is a source key ("written-en") one of the written files'?"""
    import writtensource
    return writtensource.is_key(name)


def _source_conn(code, x):
    """The connection of one source: the written one compiled in memory, any other its file's."""
    if _is_written(x):
        import writtensource
        return writtensource.connection(code, x.get("gloss"))
    return _conn(path_for("%s.%s" % (code, x["key"])))


def _bilingual_path(f):
    """The bilingual dictionary's own file, where Reading help keeps it (lib/lookup.py's DICT_DIR): dict/fa.db, a
    variety's dict/ar.egy.db.  The same folder as the own sources' in Parseh; a tool may point them apart."""
    import lookup
    return os.path.join(lookup.DICT_DIR, "%s.db" % f)


def _all(code, bilingual=None, written=None):
    """Every source of `code`: those it declares, then the bilingual dictionary where it is the language's own; with
    bilingual (or within a call that said bilingual=True), the bilingual dictionary of any other language too; with
    written, the written database last; within _written_alone, the written database alone."""
    if bilingual is None:
        bilingual = _WITH_BILINGUAL.get()
    if _ONLY_WRITTEN.get():
        return _written_sources(code, _ONLY_WRITTEN.get())
    return _declared(code) + ([_BILINGUAL_OWN[code]] if code in _BILINGUAL_OWN else []) + \
        (_bilingual_sources(code) if bilingual else []) + (_written_sources(code, written) if written else [])


def fetched(code):
    """The sources of `code` that are fetched on their own row (all but the bilingual dictionary read as its own)."""
    return [x for x in sources(code) if x.get("format") != "bilingual"]


def sources(code, bilingual=False, written=False):
    """The dictionaries in its own language `code` can have, as declared ([] for a language with none yet), each
    with the contract's {"id" ("fa.wiktionary"), "name", "licence", "url", "pages", "entries", "yield"} -- pages,
    entries and yield those of the installed file (0, 0, {} where it is not here) -- beside what lib/languages.json
    declares of it ("key", "format", "revision", "credit", ...).  bilingual: the language's bilingual dictionary
    too, as the door shows it (_bilingual_sources); written: the written database too (_written_sources)."""
    out = []
    for x in _all(code, True if bilingual else None, written or None):
        y = dict(x, id="%s.%s" % (code, x["key"]), licence=(x.get("credit") or {}).get("licence", ""),
                 url=x.get("url") or (x.get("credit") or {}).get("home", ""), pages=0, entries=0)
        y["yield"] = {}
        c = _source_conn(code, x)
        if c is not None and _is_written(x):
            y["entries"] = y["pages"] = int(dict(c.execute("SELECT key, value FROM meta")).get("entries") or 0)
        elif c is not None and x.get("format") == "bilingual":
            y["entries"] = y["pages"] = int(dict(c.execute("SELECT key, value FROM meta")).get("entries") or 0)
        elif c is not None:
            meta = dict(c.execute("SELECT key, value FROM meta"))
            try:
                y["yield"] = json.loads(meta.get("yield") or "{}")
            except ValueError:
                pass
            y["entries"] = int(meta.get("entries") or 0)
            y["pages"] = int(y["yield"].get("pages") or y["yield"].get("of_language") or 0)
            y["url"] = meta.get("url") or y["url"]
        out.append(y)
    return out


def declared(key):
    """(the language's code, its source) for a page key "fa.wiktionary" -- or "fa", its first source -- or
    (code, None)."""
    code, _, name = (key or "").partition(".")
    for x in _all(code, True if name.startswith("bilingual") else None, True if _written_name(name) else None):
        if not name or x["key"] == name:
            return code, x
    return code, None


def credit(key):
    """THE ONE CREDIT OF AN OWN SOURCE, for whatever carries its text or points into it (a bundle's glossing.json, a
    pack, an export): {"key", "name", "by", "home", "licence", "note"} exactly as lib/languages.json gives them, for
    a source key ("fa.wiktionary") or an entry id a kept sense carries ("fa.wiktionary:12"); None for anything that is
    not a declared own source ("en", "bilingual", "corpus", a typo).  A copy: changing it changes nothing here."""
    head = (key or "").partition(":")[0]
    if "." not in head:
        return None
    _code, x = declared(head)
    if x is None:
        return None
    c = x.get("credit") or {}
    out = {"key": head, "name": x.get("name") or head}
    out.update({k: c[k] for k in ("by", "home", "licence", "note") if c.get(k)})
    return out


def languages_with():
    return sorted(c for c in languages.LANGS if _declared(c))


def _dict_dir():
    import lookup                                              # asked each time: a test points DICT_DIR elsewhere
    return lookup.DICT_DIR


def path_for(key):
    code, x = declared(key)
    if (x or {}).get("format") == "bilingual":
        return _bilingual_path(x.get("file") or code)
    if _is_written(x):
        return x.get("file") or ""
    return os.path.join(_dict_dir(), "%s.own.%s.db" % (code, (x or {}).get("key", "")))


def whole_only(key):
    """May an entry of this source be carried only whole, with its credit, or not at all, and never derived from?
    The ONE data key is its record's `"derive": false` in lib/languages.json (zh.moe, the Ministry's dictionary, CC
    BY-ND 3.0 TW; docs/glossing.md "What dict gives (B)"): every caller that composes from an own source, carries one
    in a pack, an export or a synced record, asks this, and nothing else (the coordinator's ruling of 12-25).  No code
    path carries an own sense out of this computer today (tests/test_owndict_moe.py fails the day one does)."""
    _code, x = declared(key)
    return (x or {}).get("derive") is False


def _download(key):
    code, x = declared(key)
    ext = {"wikimedia-dump": ".xml.bz2", "wordnet-lmf": ".xml", "wikidata-lexemes": ".json.bz2", "moe-revised": ".zip"}.get((x or {}).get("format"), ".jsonl.gz")
    return os.path.join(_dict_dir(), "%s.own.%s%s" % (code, (x or {}).get("key", ""), ext))


def installed(key):
    if (declared(key)[1] or {}).get("format") in ("bilingual", "written"):
        return True                      # fetched as the dictionary, on its row, or shipped: nothing of its own to get
    return os.path.isfile(path_for(key))


def installed_sources(code):
    return [x for x in _all(code) if os.path.isfile(path_for("%s.%s" % (code, x["key"])))]


# ---------------------------------------------------------------- folding

_FOLD = (("ي", "ی"), ("ى", "ی"), ("ك", "ک"), ("ە", "ه"), ("ۀ", "ه"), ("ة", "ه"), ("أ", "ا"), ("إ", "ا"),
         ("آ", "ا"), ("ٱ", "ا"))


def fold(word, code=""):
    """The spelling a look-up meets the file by: joiners and spaces left out, the Arabic-script letters written
    two ways made one, marks (vowel signs, accents of a language that strips them) dropped, case folded.  Persian
    فکر کردن, فکرکردن and فکر‌کردن fold alike."""
    w = unicodedata.normalize("NFC", word or "").replace(_ZW, "").replace(" ", "").replace("\u200d", "")
    for a, b in _FOLD:
        w = w.replace(a, b)
    L = languages.LANGS.get(code)
    if L is not None and getattr(L, "_strip_re", None) is not None:
        w = L._strip_re.sub("", w)
    if L is not None and getattr(L, "script", "") == "arabic":
        # the vowel signs, written or not (صِدایِ is صدای), and the hamza above and the superscript alef
        w = "".join(ch for ch in w if not unicodedata.category(ch).startswith("M"))
    if code in ("tr", "az"):
        # Turkish's own capitals: İ is i, I is ı (Python's casefold makes İ an i with a dot above)
        w = w.replace("İ", "i").replace("I", "ı")
    return w.casefold()


def lowercase_first(word, items, head=lambda i: i):
    """A FORM WRITTEN WITHOUT CAPITALS prefers the entries written without capitals among those its fold meets:
    French c'est -> est, never the abbreviation EST; n'as-tu -> as, never the commune As (the read of 12-25, 21 of 21
    French wrong).  Where it meets none (paris), and where the form itself has a capital (Est), every one stays.
    `head(item)` is an item's headword.  One rule for every cased script; a script without case is untouched."""
    w = word or ""
    if w != w.lower() or w == w.upper():        # a capital written, or no case at all
        return items
    # a capitalised headword gives way only to ITS OWN lowercase twin among the matches: German zurzeit keeps the
    # spelling "zur Zeit", which has no twin; est drops EST and Est, whose lowercase est is there
    low = {h for h in ((head(i) or "") for i in items) if h == h.lower()}
    return [i for i in items if (head(i) or "") in low or (head(i) or "").lower() not in low]


def fold_words(text, code=""):
    """Each word of a run of words, folded: the `part` rows."""
    return [f for f in (fold(w, code) for w in re.split(r"[\s\u200c]+", text or "")) if f]


# ---------------------------------------------------------------- the store

SCHEMA = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE entry (id INTEGER PRIMARY KEY, word TEXT NOT NULL, folded TEXT NOT NULL, pos TEXT NOT NULL DEFAULT '',
                    kind TEXT NOT NULL DEFAULT 'word', sound TEXT NOT NULL DEFAULT '', hint TEXT NOT NULL DEFAULT '',
                    labels TEXT NOT NULL DEFAULT '[]', page TEXT NOT NULL DEFAULT '');
CREATE TABLE sense (id INTEGER PRIMARY KEY, entry_id INTEGER NOT NULL, n INTEGER NOT NULL, gloss TEXT NOT NULL,
                    labels TEXT NOT NULL DEFAULT '[]', gov TEXT NOT NULL DEFAULT '');
CREATE TABLE example (sense_id INTEGER NOT NULL, n INTEGER NOT NULL, text TEXT NOT NULL,
                      ref TEXT NOT NULL DEFAULT '', trans TEXT NOT NULL DEFAULT '');
CREATE TABLE related (entry_id INTEGER NOT NULL, sense_id INTEGER, rel TEXT NOT NULL, word TEXT NOT NULL,
                      folded TEXT NOT NULL);
CREATE TABLE part (folded TEXT NOT NULL, entry_id INTEGER NOT NULL, n INTEGER NOT NULL);
CREATE TABLE form (form TEXT NOT NULL, folded TEXT NOT NULL, lemma TEXT NOT NULL, tags TEXT NOT NULL DEFAULT '[]');
CREATE TABLE redirect (page TEXT NOT NULL, folded TEXT NOT NULL, target TEXT NOT NULL);
CREATE TABLE pron (entry_id INTEGER NOT NULL, n INTEGER NOT NULL, pron TEXT NOT NULL);
"""
INDEXES = """
CREATE INDEX entry_folded ON entry (folded);
CREATE INDEX entry_word ON entry (word);
CREATE INDEX sense_entry ON sense (entry_id, n);
CREATE INDEX example_sense ON example (sense_id, n);
CREATE INDEX related_entry ON related (entry_id);
CREATE INDEX related_folded ON related (folded);
CREATE INDEX related_sense ON related (sense_id);
CREATE INDEX pron_entry ON pron (entry_id, n);
CREATE INDEX part_folded ON part (folded);
CREATE INDEX form_folded ON form (folded);
CREATE INDEX redirect_folded ON redirect (folded);
"""


class Writer:
    """Writes the tables of one file as entries come: `add(entry)` with an entry as both readers make them --
    {"word", "pos", "kind", "sound", "hint", "labels", "page", "senses": [{"gloss", "labels", "examples":
    [{"text", "ref", "trans"}], "syn": [..], "ant": [..]}], "related": [(rel, word)]} -- and `form`, `redirect`."""

    def __init__(self, path, code):
        # a source whose licence forbids changing an entry (the Ministry's, CC BY-ND) is written whole: no cut
        self.gloss_max = GLOSS_MAX
        self.code = code
        self.c = sqlite3.connect(path)
        self.c.execute("PRAGMA journal_mode=OFF")
        self.c.execute("PRAGMA synchronous=OFF")
        self.c.executescript(SCHEMA)
        self.c.execute("CREATE TABLE form_raw (form TEXT, folded TEXT, lemma TEXT, tag TEXT)")   # in the file: /tmp may be small
        self.next_entry = 1
        self.next_sense = 1
        self.count = {"entries": 0, "senses": 0, "examples": 0, "idioms": 0, "proverbs": 0, "compounds": 0,
                      "phrases": 0, "sounds": 0, "hints": 0, "synonyms": 0, "forms": 0, "redirects": 0}

    def add(self, e):
        f = fold(e["word"], self.code)
        if not f or not (e.get("senses") or e.get("lemma_only")):
            return None
        if e.get("id"):                 # an id the source keeps whatever the file's order (lib/writtensource.py)
            eid = int(e["id"])
        else:
            eid = self.next_entry
            self.next_entry += 1
        kind = e.get("kind") or "word"
        self.c.execute("INSERT INTO entry VALUES (?,?,?,?,?,?,?,?,?)",
                       (eid, e["word"], f, e.get("pos") or "", kind, e.get("sound") or "", e.get("hint") or "",
                        json.dumps(list(e.get("labels") or []), ensure_ascii=False), e.get("page") or ""))
        self.count["entries"] += 1
        if not e.get("senses"):
            self.count["lemmas_without_senses"] = self.count.get("lemmas_without_senses", 0) + 1
        if len(e.get("prons") or ()) > 1:
            # every reading, one a row, the page's first first (`sound` holds that first)
            self.c.executemany("INSERT INTO pron VALUES (?,?,?)", [(eid, n, p) for n, p in enumerate(e["prons"])])
            self.count["readings"] = self.count.get("readings", 0) + len(e["prons"])
        if e.get("sound"):
            self.count["sounds"] += 1
        elif e.get("hint"):
            self.count["hints"] += 1
        plural = {"idiom": "idioms", "proverb": "proverbs", "compound-verb": "compounds", "phrase": "phrases"}
        if kind in plural:
            self.count[plural[kind]] += 1
        if kind != "word":
            for n, w in enumerate(fold_words(e["word"], self.code)):
                self.c.execute("INSERT INTO part VALUES (?,?,?)", (w, eid, n))
        for n, s in enumerate(e["senses"]):
            sid = self.next_sense
            self.next_sense += 1
            self.c.execute("INSERT INTO sense VALUES (?,?,?,?,?,?)",
                           (sid, eid, n, _cut(s["gloss"], self.gloss_max),
                            json.dumps(list(s.get("labels") or []), ensure_ascii=False), s.get("gov") or ""))
            self.count["senses"] += 1
            for k, x in enumerate((s.get("examples") or [])[:EXAMPLES_PER_SENSE]):
                self.c.execute("INSERT INTO example VALUES (?,?,?,?,?)",
                               (sid, k, _cut(x["text"], EXAMPLE_MAX), x.get("ref") or "", x.get("trans") or ""))
                self.count["examples"] += 1
            for rel in ("syn", "ant"):
                for w in s.get(rel) or ():
                    self._related(eid, sid, rel, w)
        for rel, w in e.get("related") or ():
            self._related(eid, None, rel, w)
        return eid

    def _related(self, eid, sid, rel, w):
        w = (w or "").strip()
        if not w or rel not in RELS:
            return
        self.c.execute("INSERT INTO related VALUES (?,?,?,?,?)", (eid, sid, rel, w, fold(w, self.code)))
        if rel == "syn":
            self.count["synonyms"] += 1

    def form(self, form, lemma, tags=()):
        # a row per tag, merged at close into one row per form and lemma: German lists lieben as a form of lieb
        # under eleven readings (3.0 million rows, 0.8 million pairs)
        if form and lemma and form != lemma:
            f = fold(form, self.code)
            for t in (list(tags) or [""]):
                self.c.execute("INSERT INTO form_raw VALUES (?,?,?,?)", (form, f, lemma, t))

    def unsorted(self, page, words):
        """A page's unsorted English list (wikiparse.UNSORTED): a table of its own, made by the first list, read only
        as a witness (unsorted() below), never a sense."""
        words = [w for w in words if w]
        if not page or not words:
            return
        if not self.count.get("unsorted_pages"):
            self.c.execute("CREATE TABLE unsorted (page TEXT NOT NULL, folded TEXT NOT NULL, n INTEGER NOT NULL, "
                           "word TEXT NOT NULL)")
            self.count["unsorted_pages"] = self.count["unsorted_words"] = 0
        self.c.executemany("INSERT INTO unsorted VALUES (?,?,?,?)",
                           [(page, fold(page, self.code), n, w) for n, w in enumerate(words)])
        self.count["unsorted_pages"] += 1
        self.count["unsorted_words"] += len(words)

    def redirect(self, page, target):
        if page and target and page != target:
            self.c.execute("INSERT INTO redirect VALUES (?,?,?)", (page, fold(page, self.code), target))
            self.count["redirects"] += 1

    def close(self, meta, keep=False):
        """Finish the file; keep: an in-memory one (lib/writtensource.py) is left open, unvacuumed, and returned."""
        self.c.execute("INSERT INTO form SELECT form, folded, lemma, json_group_array(tag) FILTER (WHERE tag != '') "
                       "FROM (SELECT DISTINCT form, folded, lemma, tag FROM form_raw) GROUP BY folded, lemma, form")
        self.c.execute("DROP TABLE form_raw")
        self.count["forms"] = self.c.execute("SELECT COUNT(*) FROM form").fetchone()[0]
        self.c.executescript(INDEXES)
        if self.count.get("unsorted_pages"):
            self.c.execute("CREATE INDEX unsorted_folded ON unsorted (folded, n)")
        for k, v in dict(meta, **{k: str(v) for k, v in self.count.items()}).items():
            self.c.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (k, str(v)))
        self.c.commit()
        if keep:
            return self.c
        self.c.execute("VACUUM")
        self.c.close()


# ---------------------------------------------------------------- B1: kaikki's ready extracts of the editions

# kaikki's part of speech -> UD's word (lower case), and the kind an entry is
_KAIKKI_POS = {"noun": "noun", "verb": "verb", "adj": "adj", "adv": "adv", "name": "propn", "pron": "pron",
               "num": "num", "intj": "intj", "conj": "cconj", "prep": "adp", "postp": "adp", "article": "det",
               "det": "det", "particle": "part", "suffix": "suffix", "prefix": "prefix", "affix": "affix",
               "abbrev": "abbrev", "phrase": "phrase", "proverb": "phrase", "adv_phrase": "adv",
               "prep_phrase": "adp", "symbol": "sym", "character": "sym", "idiom": "phrase", "adj_noun": "adj",
               "adnominal": "det", "counter": "noun", "classifier": "noun", "participle": "verb",
               "contraction": "adp", "onomatopoeia": "intj", "typographic variant": "",
               "unknown": ""}                 # zh: a page headed only "釋義" (meaning) names no part of speech
# WHAT AN EDITION WRITES ITS OWN WAY.  The pronunciation a learner reads: the kana of a Japanese word (a form tagged
# `transliteration`), Mandarin's Pinyin for a Chinese one; IPA elsewhere.  Japanese lists its conjugations in the
# entry's own `forms` (no record of their own, as other editions give): they become form rows.
_KAIKKI_READING = {"ja": ("form", "transliteration"), "zh": ("zh_pron", "Pinyin")}
_KAIKKI_ENTRY_FORMS = {"ja"}
_ZH_STANDARD = {"Mandarin", "Standard-Chinese", "Pinyin", "Hanyu-Pinyin"}
_FORM_SKIP = {"transliteration", "romanization", "kanji", "table-tags", "inflection-template", "class", "canonical"}
_FORM_TAGS = {"form-of", "alt-of", "misspelling"}
# A GLOSS THAT ONLY POINTS AT A SYNONYM ("oda kelimesinin eş anlamlısı": a synonym of oda) is kept as the sense, and
# the word it names is that sense's synonym too
_SYN_OF = {"tr": re.compile(r"^(.+?) kelimesinin eş anlamlısı\.?$")}
# a form named in its gloss where the edition left out form_of (888 Italian senses): a form row, not a sense
_FORM_GLOSS = {"it": re.compile(r"^(?:prima|seconda|terza) persona (?:singolare|plurale) .*? di ([^\s,;.]+)\s*\.?$")}


def _clean_pron(p):
    """A pronunciation as an edition writes it, its markup and placeholders out: `^((h muet)) \\ɔm\\` -> `\\ɔm\\`,
    `[…]` -> "", `/,pɔ/` -> `/pɔ/`, `/pja'tʃere` -> `/pja'tʃere/` (turn 3: the readers' malformed sounds)."""
    p = re.sub(r"\^\(\([^()]*\)\)\s*", "", (p or "").strip())
    if re.fullmatch(r"[\[\(/\\]?\s*(?:…|\.\.\.|-|\?)?\s*[\]\)/\\]?", p):
        return ""
    p = re.sub(r"^([/\[\\])\s*[,，]\s*", r"\1", p)
    p = re.sub(r"^([/\[\\])\s+|\s+([/\]\\])$", lambda m: m.group(1) or m.group(2), p)
    for a in "/\\":
        if p.count(a) == 1:
            p = a + p if p.endswith(a) else p + a
    return p
# grammar shorthand a page leaves beside the headword where its definition should be (it: "casa ( approfondimento)
# f sing")
_NOT_A_GLOSS = re.compile(r"\([^()]*\)|\b(?:f|m|sing|pl|inv|s|agg|sost|n)\b\.?", re.I)


# an edition's placeholder for a sense nobody has written yet (the readers of 60 common words, turn 5): Italian
# "definizione mancante; se vuoi, aggiungila tu" (9,391 senses), Chinese "此詞的含意不確定。" (148)
_PLACEHOLDER = re.compile(r"^\s*(?:definizione mancante\b|此詞的含意不確定)")


# THE POINTER TO THE PARTS IS NO DEFINITION (a0.8.7, lane j2's point 4).  English Wiktionary's {{&lit}} writes
# "Used other than figuratively or idiomatically: see live, in." under a phrase -- in every language's entries, so in
# every bilingual dictionary (2,980 lines of dict/en.db, 235 of zh.db, 184 of it.db, ...) -- and Chinese Wiktionary's
# own edition writes "仅按字面意思，并无比喻或俗语义；参见炒、魷魚" (74 senses).  It says where the meaning is (in the
# parts); read as a definition it gave the lexicon's list of synonyms "in" for "live in", "lo" for "is it".  The other
# editions write a literal meaning as a meaning ("Au sens propre, ..."), which is one, and is kept.
_EN_LIT = re.compile(r"(?:(?:often|also)\s+)?used\s+other\s+than\s+(?:figuratively\s+or\s+idiomatically|as\s+an\s+idiom)",
                     re.I)
_ZH_LIT = re.compile(r"[僅仅]按字面意思，[並并][無无]比喻或俗[語语][義义]；[參参]見?见?[^：:]*(?:[：:]\s*(.*))?$")


def unpoint(line):
    """`line` without the pointer to the parts it holds: "" for a line that is nothing else, the line as it is when
    it holds none.  "old cow; used other than figuratively or idiomatically: see 老, 牛." -> "old cow"; "Often used
    other than figuratively or idiomatically: an assault that is verbal." -> "an assault that is verbal."  The one
    test for every reader of a dictionary line (lib/getdict.py at the build, this module's entries, the lexicon)."""
    t = line or ""
    m = _ZH_LIT.search(t)
    if m:
        before, rest = t[:m.start()], (m.group(1) or "")
    else:
        m = _EN_LIT.search(t)
        if not m:
            return t
        before, after = t[:m.start()], t[m.end():]
        a = re.match(r"\s*(?:;[^:]*)?[:,]\s*(.*)$", after)
        rest = a.group(1) if a else after
        if re.match(r"\(?see\b", rest, re.I) or " + " in rest:      # "see live, in"; "بد (bad) + رنگ (rang)"
            rest = ""
    before = before.rstrip(" ;:,(（；：，")
    rest = rest.strip().rstrip(";；").strip()
    return (before + "; " + rest if before and rest else before or rest).strip()


def _no_gloss(gloss, word):
    """Is `gloss` the headword and shorthand only, or a placeholder, no definition?"""
    if _PLACEHOLDER.match(gloss):
        return True
    rest = re.sub(r"[\s.,;:]+", " ", _NOT_A_GLOSS.sub(" ", gloss)).strip()
    return not rest or rest.casefold() == word.casefold()


# A page's switches to the wiki software, left in kaikki's text (the Chinese edition's "__NOTITLECONVERT__", 1,894
# definitions of 2026-12): no word of the dictionary's.  A blank to fill in ("_____") is not one.
_WIKI_SWITCH = re.compile(r"__[A-Z]{3,}__")


def _clean_word(w):
    """A synonym as the extract gives it, or "" where it is a piece of a sentence the extract cut at a comma
    ("(per es. palazzo d'abitazione", "industriale)")."""
    w = re.sub(r"\s+", " ", w or "").strip()
    if not w or w.count("(") != w.count(")") or len(w.split()) > 5:
        return ""
    return w


def _kaikki_kind(o, word, code=""):
    pos = o.get("pos") or ""
    if pos == "proverb":
        return "proverb"
    if pos in ("idiom",) or "idiomatic" in (o.get("tags") or []):
        return "idiom"
    if " " in word.strip():
        if pos == "phrase":
            return "idiom"
        if pos == "verb":
            # a light verb with its word (yardım etmek); any other verb of several words is a verbal idiom
            # (demander la lune, göz atmak)
            return "compound-verb" if _compound(word.split(), code) else "idiom"
        return "phrase"
    return "word"


def _kaikki_entry(o, code):
    """One kaikki record of the language -> (an entry for the Writer or None, [(form, lemma, tags)])."""
    word = (o.get("word") or "").strip()
    forms, senses = [], []
    for s in o.get("senses") or ():
        tags = list(s.get("tags") or [])
        if s.get("form_of") or s.get("alt_of"):
            for f in (s.get("form_of") or []) + (s.get("alt_of") or []):
                if f.get("word"):
                    forms.append((word, f["word"], [t for t in tags if t not in _FORM_TAGS]))
            continue
        gl = [g for g in (s.get("glosses") or []) if g and g.strip()]
        if not gl or "no-gloss" in tags:
            continue
        gloss = unpoint(re.sub(r"\s+", " ", _WIKI_SWITCH.sub(" ", gl[-1])).strip())
        if not gloss or _no_gloss(gloss, word):
            continue
        fm = _FORM_GLOSS.get(code) and _FORM_GLOSS[code].match(gloss)
        if fm and fm.group(1) != word:
            forms.append((word, fm.group(1), []))
            continue
        labels = [t for t in tags if t not in _FORM_TAGS] + list(s.get("raw_tags") or []) + list(s.get("topics") or [])
        ex = []
        for x in s.get("examples") or ():
            t = re.sub(r"\s+", " ", _WIKI_SWITCH.sub(" ", x.get("text") or "")).strip()
            if t and all(t != y["text"] for y in ex):
                ex.append({"text": t, "ref": (x.get("ref") or "").strip(),
                           "trans": (x.get("translation") or x.get("english") or "").strip()})
        syn = [_clean_word(y.get("word")) for y in s.get("synonyms") or ()]
        m = _SYN_OF.get(code) and _SYN_OF[code].match(gloss)
        if m:
            syn.append(m.group(1))
        senses.append({"gloss": gloss, "labels": _uniq(labels), "examples": ex, "syn": [y for y in syn if y],
                       "ant": [y for y in (_clean_word(z.get("word")) for z in s.get("antonyms") or ()) if y],
                       "index": str(s.get("sense_index") or "")})
    reading = _KAIKKI_READING.get(code)
    if code in _KAIKKI_ENTRY_FORMS or (reading and reading[0] == "form"):
        for f in o.get("forms") or ():
            ft = set(f.get("tags") or ())
            fw = (f.get("form") or "").strip()
            if not fw or fw == word or " " in fw and " " not in word:
                continue
            if reading and reading[0] == "form" and reading[1] in ft:
                forms.append((fw, word, ["reading"]))           # ほご, the reading of 保護, finds 保護
            elif code in _KAIKKI_ENTRY_FORMS and not ft & _FORM_SKIP and ft:
                forms.append((fw, word, sorted(ft)))
    if not senses:
        return None, forms
    # entry-level synonyms name the sense they belong to by its gloss, or by its number (sense_index)
    by_gloss = {s["gloss"]: s for s in senses}
    by_gloss.update({"#" + s["index"]: s for s in senses if s["index"]})
    related = []
    for rel, key in (("syn", "synonyms"), ("ant", "antonyms")):
        for y in o.get(key) or ():
            w = _clean_word(y.get("word"))
            if not w:
                continue
            s = by_gloss.get(re.sub(r"\s+", " ", (y.get("sense") or "")).strip()) or \
                by_gloss.get("#" + str(y.get("sense_index") or "").split(",")[0].strip())
            if s is not None:
                s[rel].append(w)
            else:
                related.append((rel, w))
    for rel, key in (("idiom", "idioms"), ("idiom", "expressions"), ("idiom", "phrases"), ("proverb", "proverbs"),
                     ("derived", "derived"), ("see", "related")):
        for y in o.get(key) or ():
            if y.get("word"):
                related.append((rel, y["word"]))
    sound = ""
    prons = []
    if code == "zh":
        # MANDARIN'S PINYIN ONLY, ONE READING A ROW (lane sound, turn 6): a reading tagged Mandarin and Pinyin with no
        # place of its own (Chengdu, Dongan ... are other varieties), split where the page joins two ("fǎyǔ，fàyǔ"),
        # its tone notes out ("zhèi (zhe⁴, zhei⁴)"); none, and the entry has none -- never another variety's IPA
        # (這隻 /li̯a³¹ t͡sak̚²/ is Hakka)
        for x in o.get("sounds") or ():
            t = set(x.get("tags") or ())
            if x.get("zh_pron") and {"Mandarin", "Pinyin"} <= t and t <= _ZH_STANDARD:
                for r in re.split(r"\s*[，,]\s*", re.sub(r"\s*\([^()]*\)", "", x["zh_pron"])):
                    if r.strip() and r.strip() not in prons:
                        prons.append(r.strip())
        sound = prons[0] if prons else ""
        reading = None
    elif reading and reading[0] == "form":
        sound = next((f["form"] for f in o.get("forms") or () if reading[1] in (f.get("tags") or ())
                      and f.get("form")), "")
    elif reading:
        sound = next((x[reading[0]] for x in o.get("sounds") or () if x.get(reading[0])
                      and reading[1] in (x.get("tags") or ())), "")
    for x in o.get("sounds") or ():
        if sound or code == "zh":
            break
        if x.get("ipa"):
            sound = x["ipa"]
            break
    for s in senses:
        s.pop("index", None)
    sound = _clean_pron(sound)
    if code == "ja":
        word, sound, forms = _ja_spelling(o, word, sound, senses, forms)
        if word is None:
            return None, forms
    return {"word": word, "pos": _KAIKKI_POS.get(o.get("pos") or "", o.get("pos") or ""),
            "kind": _kaikki_kind(o, word, code), "sound": sound, "prons": prons, "labels": _uniq(list(o.get("tags") or [])),
            "page": word, "senses": senses, "related": related}, forms


_KANA = re.compile(r"^[\u3040-\u30ff\u30fc\u30fb]+$")
_JA_ON = {"go-on", "kan-on", "kan-yo-on", "to-on", "so-on"}
# a kanji page that only points at the kana page defining the word: 食べる "たべるの漢字表記。"
_JA_POINTER = re.compile(r"^[\u3040-\u30ff\u30fc]+の(?:漢字)?表記。?$")


def _ja_spelling(o, word, sound, senses, forms):
    """THE JAPANESE EDITION DEFINES A WORD ON ITS KANA PAGE (みず, たべる) and lists the spellings a reader meets as
    forms tagged `kanji` (水; 食べる).  The entry is put under its first kanji spelling with the kana as its sound:
    水 then finds water, not every みず (needle's eye 針孔, 瑞), and みず finds all three.  A kanji page that only
    points at the kana page is left out (the kana page's entry is under that spelling already).  A kanji's own
    page lists every on and kun reading: its sound is the reading its first sense names, （て）, or none.
    -> (headword or None, sound, forms)"""
    if senses and all(_JA_POINTER.match(x["gloss"]) for x in senses):
        return None, sound, forms
    kanji = [f["form"].strip() for f in o.get("forms") or () if "kanji" in (f.get("tags") or ()) and f.get("form")]
    if kanji and _KANA.match(word):
        head = kanji[0]
        forms = [(fw if fw != head else word, head, t) for fw, _l, t in forms]
        forms += [(word, head, ["reading"])] + [(k, head, ["kanji"]) for k in kanji[1:]]
        return head, word, forms
    readings = [f for f in o.get("forms") or () if "transliteration" in (f.get("tags") or ())]
    if len(readings) > 1 and any(set(f.get("tags") or ()) & (_JA_ON | {"kun"}) for f in readings):
        named = re.match(r"^[（(]([\u3040-\u30ff]+)[）)]", senses[0]["gloss"]) if senses else None
        sound = named.group(1) if named and any(f.get("form") == named.group(1) for f in readings) else ""
    return word, sound, forms


def _uniq(xs):
    out = []
    for x in xs:
        if x and x not in out:
            out.append(x)
    return out


def read_kaikki(path, code, w, meter=None, size=None):
    """Every record of `code` in a kaikki edition's raw extract into the Writer `w`; -> {"records", "of_language"}."""
    seen = {"records": 0, "of_language": 0}
    with open(path, "rb") as raw:
        with gzip.open(raw, "rt", encoding="utf-8") as fh:
            for line in fh:
                seen["records"] += 1
                if meter is not None and seen["records"] % 2000 == 0:
                    meter.at(min(raw.tell(), size or raw.tell()))
                try:
                    o = json.loads(line)
                except ValueError:
                    continue
                if o.get("redirect") and o.get("title"):
                    w.redirect(o["title"], o["redirect"])
                    continue
                if o.get("lang_code") != code:
                    continue
                if o.get("pos") == "soft-redirect":
                    # a spelling that only sends to another (Chinese 教会 -> 教會)
                    for t in o.get("redirects") or ():
                        w.redirect(o.get("word") or "", t)
                    continue
                seen["of_language"] += 1
                e, forms = _kaikki_entry(o, code)
                for f, lemma, tags in forms:
                    w.form(f, lemma, tags)
                if e is not None:
                    w.add(e)
    return seen


# ---------------------------------------------------------------- a wordnet (KeNet), in WN-LMF

_WN_POS = {"n": "noun", "v": "verb", "a": "adj", "s": "adj", "r": "adv", "i": "intj", "c": "cconj", "p": "adp"}
# the verbs a Turkish compound verb is made with (göz atmak is an idiom; yardım etmek a compound verb)
_LIGHT = {"tr": ("etmek", "olmak", "yapmak", "kılmak", "eylemek", "edilmek", "olunmak", "buyurmak")}


def _compound(ws, code):
    """A compound verb is ONE word with its light verb (yardım etmek); a light verb at the end of a longer verb
    makes it an idiom (anadan yeni doğmuş gibi olmak), and a compound verb inside one (birlikte hareket etmek) is
    hareket's (turn 3: the reader of 60 Turkish words)."""
    return len(ws) == 2 and ws[-1] in _LIGHT.get(code, ())


def _xlsx_rows(data):
    """The rows of a spreadsheet's first sheet, each {column letter: text}, read with the standard library (its
    shared strings, then sheet1.xml)."""
    import xml.etree.ElementTree as ET
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    z = zipfile.ZipFile(io.BytesIO(data))
    strings = []
    if "xl/sharedStrings.xml" in z.namelist():
        for _ev, el in ET.iterparse(z.open("xl/sharedStrings.xml")):
            if el.tag == ns + "si":
                strings.append("".join(t.text or "" for t in el.iter(ns + "t")))
                el.clear()
    sheet = sorted(n for n in z.namelist() if n.startswith("xl/worksheets/sheet"))[0]
    for _ev, el in ET.iterparse(z.open(sheet)):
        if el.tag == ns + "row":
            row = {}
            for c in el.findall(ns + "c"):
                col, v = re.match(r"[A-Z]+", c.get("r") or "A").group(0), c.find(ns + "v")
                if c.get("t") == "s" and v is not None:
                    row[col] = strings[int(v.text)]
                elif c.get("t") == "inlineStr":
                    row[col] = "".join(t.text or "" for t in c.iter(ns + "t"))
                elif v is not None:
                    row[col] = v.text or ""
            yield row
            el.clear()


# the Ministry's part of speech, written [名] above its senses, in the own dictionaries' words
_MOE_POS = {"名": "noun", "動": "verb", "形": "adj", "副": "adv", "代": "pron", "助": "part", "介": "adp", "連": "cconj",
            "歎": "intj", "嘆": "intj", "擬": "intj", "量": "classifier", "綴": "affix"}


def read_moe(path, code, w, meter=None, size=None):
    """The Ministry of Education's Revised Mandarin Chinese Dictionary (重編國語辭典修訂本), its zip of one
    spreadsheet: a row per headword and reading.  Its licence (CC BY-ND 3.0 TW and the Ministry's 使用說明) forbids
    changing an entry or converting it to simplified characters: each is stored as written, in traditional
    characters, and found from simplified by letters.json's variants of the query, never of the entry.  The 釋義
    column: a part of speech in brackets ([名]) opens an entry of it; under it each line is a sense, its leading
    number the order only; a line wholly in parentheses is a note on the reading, no sense; the pinyin is the sound.
    A headword the Ministry draws as a picture (&8ff0._104_0.gif;, a character Unicode lacks) cannot be typed: left
    out.  -> {"rows", "heads_drawn_as_pictures", "notes"}"""
    w.gloss_max = 1 << 16
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if n.endswith(".xlsx") and "欄位" not in n]
        if not names:
            raise SystemExit("the Ministry's file holds no dictionary spreadsheet")
        data = z.read(names[0])
    yld = {"rows": 0, "heads_drawn_as_pictures": 0, "notes": 0}
    head = None
    for row in _xlsx_rows(data):
        if head is None:
            head = {v.strip(): k for k, v in row.items()}
            continue
        get = lambda name: (row.get(head.get(name, "")) or "").replace("_x000D_", "").strip()   # noqa: E731
        yld["rows"] += 1
        if meter is not None and yld["rows"] % 2000 == 0:
            meter.at(min(size or 0, yld["rows"]))
        word = get("字詞名")
        if not word or re.search(r"&[0-9a-f]+\._\d+_\d+\.gif;", word):
            yld["heads_drawn_as_pictures"] += bool(word)
            continue
        parts, pos = [], ""
        for line in get("釋義").split("\n"):
            line = line.strip()
            if not line:
                continue
            m = re.match(r"^\[([^\[\]]+)\]$", line)
            if m:
                pos = _MOE_POS.get(re.split(r"[、,]", m.group(1))[0], "")
                parts.append((pos, []))
                continue
            if re.match(r"^[（(].*[）)]$", line):
                yld["notes"] += 1
                continue
            if not parts:
                parts.append(("", []))
            parts[-1][1].append(re.sub(r"^\d+\.", "", line))
        related = [("syn", y) for y in re.split(r"[、，,]", get("相似詞")) if y.strip()] + \
                  [("ant", y) for y in re.split(r"[、，,]", get("相反詞")) if y.strip()]
        for i, (p, lines) in enumerate(parts):
            if lines:
                w.add({"word": word, "pos": p, "sound": get("漢語拼音"),
                       "senses": [{"gloss": g, "labels": [], "examples": []} for g in lines],
                       "related": related if i == 0 else []})
    return yld


def read_wordnet(path, code, w, meter=None, size=None):
    """A wordnet in the Global WordNet Association's LMF (KeNet): each lemma an entry, each of its senses the
    definition of its synset, the synset's examples, its other members as the sense's synonyms, the members of an
    antonym synset as its antonyms.  A lemma in parentheses ("(özel isim)") stands for a class, not a word: left
    out.  -> {"lemmas", "synsets", "lemmas_without_definition"}"""
    import xml.etree.ElementTree as ET
    lemmas, synsets = [], {}
    raw = open(path, "rb")
    try:
        for _ev, el in ET.iterparse(raw, events=("end",)):
            tag = el.tag.rsplit("}", 1)[-1]
            if tag == "LexicalEntry":
                lem = el.find("{*}Lemma") if el.find("{*}Lemma") is not None else el.find("Lemma")
                if lem is not None:
                    lemmas.append((lem.get("writtenForm") or "", lem.get("partOfSpeech") or "",
                                   [x.get("synset") for x in el if x.tag.rsplit("}", 1)[-1] == "Sense"]))
                el.clear()
            elif tag == "Synset":
                kids = [(k.tag.rsplit("}", 1)[-1], k) for k in el]
                synsets[el.get("id")] = {
                    "def": next((re.sub(r"\s+", " ", k.text or "").strip() for t, k in kids if t == "Definition"), ""),
                    "ex": [re.sub(r"\s+", " ", k.text or "").strip() for t, k in kids if t == "Example" and k.text],
                    "ant": [k.get("target") for t, k in kids if t == "SynsetRelation" and k.get("relType") == "antonym"],
                    "members": []}
                el.clear()
            if meter is not None and len(lemmas) % 5000 == 0:
                meter.at(min(raw.tell(), size or raw.tell()))
    finally:
        raw.close()
    for word, _pos, sids in lemmas:
        for sid in sids:
            if sid in synsets:
                synsets[sid]["members"].append(word)
    light = _LIGHT.get(code, ())
    no_def = 0
    for word, pos, sids in lemmas:
        word = word.strip()
        if not word or word.startswith("("):
            continue
        senses = []
        for sid in sids:
            ss = synsets.get(sid)
            if not ss or not ss["def"]:
                continue
            ant = [m for t in ss["ant"] for m in synsets.get(t, {}).get("members", ())]
            senses.append({"gloss": ss["def"], "labels": [], "syn": [m for m in ss["members"] if m != word],
                           "ant": ant, "examples": [{"text": t, "ref": ""} for t in ss["ex"]]})
        if not senses:
            no_def += 1
            continue
        ws = word.split()
        kind = "word"
        if len(ws) > 1:
            kind = ("compound-verb" if _compound(ws, code) else "idiom") if pos == "v" else "phrase"
        w.add({"word": word, "pos": _WN_POS.get(pos, pos), "kind": kind, "sound": "", "hint": "", "labels": [],
               "page": word, "senses": senses, "related": []})
    return {"lemmas": len(lemmas), "synsets": len(synsets), "lemmas_without_definition": no_def}


# ---------------------------------------------------------------- Wikidata's lexemes (Arabic's second source)

# a lexeme's lexical category (a Wikidata item) -> a part of speech as the other sources write it
_WD_POS = {"Q1084": "noun", "Q24905": "verb", "Q34698": "adj", "Q380057": "adv", "Q4833830": "prep",
           "Q36484": "conj", "Q36224": "pron", "Q83034": "intj", "Q63116": "num", "Q147276": "name",
           "Q184943": "particle", "Q576271": "det", "Q187931": "phrase", "Q184511": "phrase", "Q35102": "proverb",
           "Q1153504": "adj", "Q10401562": "name", "Q9788": "character", "Q62155": "prefix", "Q102047": "suffix"}
# a form's grammatical features (items) -> the tags the other sources give a form row
_WD_FEATURES = {"Q110786": "singular", "Q146786": "plural", "Q110022": "dual", "Q499327": "masculine",
                "Q1775415": "feminine", "Q192613": "present", "Q1240211": "past", "Q22716": "imperative",
                "Q21714344": "first-person", "Q51929049": "second-person", "Q51929074": "third-person",
                "Q131105": "nominative", "Q146233": "genitive", "Q146078": "accusative", "Q53997851": "definite",
                "Q53997857": "indefinite", "Q682111": "subjunctive", "Q12230930": "jussive", "Q1317831": "passive",
                "Q1317831x": "active", "Q179230": "infinitive", "Q1350145": "verbal noun", "Q814722": "participle"}


def _wd_value(d, code):
    """The text of a lemma, representation or gloss in `code` (ar, or a variant of it: ar-x-...), or ""."""
    if not d:
        return ""
    v = d.get(code) or next((x for k, x in d.items() if k.split("-")[0] == code), None)
    return ((v or {}).get("value") or "").strip()


def read_lexemes(path, code, qid, w, meter=None, size=None):
    """Every lexeme of the language `qid` (Arabic: Q13955) in Wikidata's lexeme dump into the Writer `w`.  A sense
    counts only where it is glossed in the language itself: one glossed only in English (or Bengali, French ...) is
    no sense of a dictionary in its own language and is counted apart.  A lexeme with no such sense is no entry, and
    its forms are not kept (they would lead to nothing in this file).  Usage examples (P5831) go to the sense they
    demonstrate (P6072); synonyms and antonyms (P5973, P5974) name another sense, read as that sense's lemma."""
    import bz2
    seen = {"lexemes": 0, "with_senses": 0, "senses_in_arabic": 0, "senses_in_other_languages_only": 0,
            "forms_of_entries": 0, "forms_all": 0}
    needle = ('"language":"%s"' % qid).encode()
    lemma_of, pending = {}, []
    with open(path, "rb") as raw:
        fh = bz2.open(raw, "rb")
        n = 0
        for line in fh:
            n += 1
            if meter is not None and n % 5000 == 0:
                meter.at(min(raw.tell(), size or raw.tell()))
            if needle not in line.replace(b'": "', b'":"'):
                continue
            try:
                o = json.loads(line.rstrip(b",\n\r "))
            except ValueError:
                continue
            if o.get("type") != "lexeme" or o.get("language") != qid:
                continue
            lemma = _wd_value(o.get("lemmas"), code)
            if not lemma:
                continue
            seen["lexemes"] += 1
            forms = [(_wd_value(f.get("representations"), code), f.get("grammaticalFeatures") or [])
                     for f in o.get("forms") or ()]
            seen["forms_all"] += sum(1 for f, _t in forms if f)
            examples = {}
            for cl in (o.get("claims") or {}).get("P5831") or ():
                v = ((cl.get("mainsnak") or {}).get("datavalue") or {}).get("value") or {}
                if not v.get("text") or (v.get("language") or code).split("-")[0] != code:
                    continue
                for q in (cl.get("qualifiers") or {}).get("P6072") or ():
                    sid = (((q.get("datavalue") or {}).get("value")) or {}).get("id")
                    if sid:
                        examples.setdefault(sid, []).append({"text": v["text"].strip(), "ref": "", "trans": ""})
            senses = []
            for s in o.get("senses") or ():
                g = _wd_value(s.get("glosses"), code)
                if not g:
                    if s.get("glosses"):
                        seen["senses_in_other_languages_only"] += 1
                    continue
                lemma_of[s.get("id")] = lemma
                rel = {}
                for prop, key in (("P5973", "syn"), ("P5974", "ant")):
                    for cl in (s.get("claims") or {}).get(prop) or ():
                        t = (((cl.get("mainsnak") or {}).get("datavalue") or {}).get("value") or {}).get("id")
                        if t:
                            rel.setdefault(key, []).append(t)
                senses.append({"gloss": re.sub(r"\s+", " ", g), "labels": [], "syn": [], "ant": [],
                               "examples": examples.get(s.get("id"), []), "_rel": rel})
            if not senses:
                continue
            seen["with_senses"] += 1
            seen["senses_in_arabic"] += len(senses)
            pos = _WD_POS.get(o.get("lexicalCategory") or "", "")
            kind = "proverb" if pos == "proverb" else ("phrase" if " " in lemma else "word")
            if kind == "phrase" and o.get("lexicalCategory") == "Q184511":
                kind = "idiom"
            for f, feats in forms:
                if f and f != lemma:
                    w.form(f, lemma, [_WD_FEATURES[q] for q in feats if q in _WD_FEATURES])
                    seen["forms_of_entries"] += 1
            pending.append({"word": lemma, "pos": "" if pos == "proverb" else pos, "kind": kind,
                            "sound": lemma if _VOWEL_SIGNS.search(lemma) else "", "hint": "", "labels": [],
                            "page": o.get("id") or "", "senses": senses, "related": []})
    # a synonym names a sense of another lexeme: its lemma, once every lexeme is read
    for e in pending:
        for s in e["senses"]:
            for key, ids in s.pop("_rel").items():
                s[key].extend(lemma_of[i] for i in ids if i in lemma_of and lemma_of[i] != e["word"])
        w.add(e)
    return seen


_VOWEL_SIGNS = re.compile("[\u064b-\u0652\u0670]")


# ---------------------------------------------------------------- reading it

def _conn(path):
    have = getattr(_CONNS, "map", None)
    if have is None:
        have = _CONNS.map = {}
    try:
        st = os.stat(path)
        stamp = (st.st_mtime_ns, st.st_size)
    except OSError:
        have.pop(path, None)
        return None
    got = have.get(path)
    if got and got[0] == stamp:
        return got[1]
    try:
        c = sqlite3.connect("file:%s?mode=ro" % path, uri=True, check_same_thread=False)
        c.execute("SELECT 1 FROM entry LIMIT 1")
    except sqlite3.Error:
        return None
    have[path] = (stamp, c)
    return c


# The bilingual dictionary's tags (lib/lookup.py reads them: `obsolete`, `archaic`, `figurative`, ...) for the
# labels an edition writes in its own words, or in English words of its own (kaikki's Italian `figuratively`, its
# Turkish `metaphoric`).  A sense keeps its own labels and gains the tag beside them.
TAGS = {
    # Persian (fa.wiktionary)
    "عامیانه": "colloquial", "گفتگو": "colloquial", "گفتاری": "colloquial", "محاوره": "colloquial",
    "کنایه": "figurative", "مجاز": "figurative", "مجازی": "figurative", "استعاره": "figurative",
    "قدیم": "archaic", "قدیمی": "archaic", "کهن": "archaic", "کهن‌واژه": "archaic", "منسوخ": "obsolete",
    "ادبی": "literary", "شاعرانه": "poetic", "طنز": "humorous", "رکیک": "vulgar", "زشت": "vulgar",
    "گویشی": "dialectal", "لهجه": "dialectal", "اصفهانی": "dialectal", "مشهدی": "dialectal", "بوشهری": "dialectal",
    "کازرونی": "dialectal", "همدانی": "dialectal", "سبزواری": "dialectal", "قزوینی": "dialectal",
    "شاهرودی": "dialectal", "یزدی": "dialectal", "تهرانی": "dialectal", "هراتی": "dialectal", "قهرودی": "dialectal",
    "غیررسمی": "colloquial", "توهین‌آمیز": "derogatory", "دشنام": "vulgar", "نادر": "rare", "کم‌کاربرد": "rare", "رسمی": "formal",
    # Arabic (ar.wiktionary)
    "متعد": "transitive", "لازم": "intransitive", "قديم": "archaic", "كناية": "figurative", "عامية": "colloquial",
    "مهجور": "obsolete", "مهين": "derogatory", "بذيء": "vulgar",
    # Hindi (hi.wiktionary, the Shabdsagar's abbreviations)
    "पुं॰": "masculine", "स्त्री॰": "feminine", "स॰": "transitive", "अ॰": "intransitive", "पु": "archaic",
    "अपमानजनक": "derogatory", "नवशब्द": "neologism",
    "cognom": "surname", "prenom": "given-name",
    # kaikki's English words of the other editions
    "figuratively": "figurative", "metaphoric": "figurative", "metaphorically": "figurative",
    "informal": "colloquial", "familiar": "colloquial", "slang": "slang", "dialectal": "dialectal",
    "obsolete": "obsolete", "archaic": "archaic", "dated": "dated", "literary": "literary", "poetic": "poetic",
    "rare": "rare", "humorous": "humorous", "vulgar": "vulgar", "derogatory": "derogatory", "formal": "formal",
    "colloquial": "colloquial", "idiomatic": "idiomatic", "regional": "regional",
    "transitive": "transitive", "intransitive": "intransitive", "masculine": "masculine", "feminine": "feminine",
    "outdated": "dated", "pejorative": "derogatory", "offensive": "derogatory", "neologism": "neologism",
}
_UNDER_RELS = ("idiom", "proverb", "compound-verb")


def tags(labels):
    """An edition's labels with the bilingual dictionary's tags they mean added after them (once each)."""
    out = list(labels)
    for x in labels:
        t = TAGS.get(x)
        if t and t not in out:
            out.append(t)
    return out


def _id(code, x, rowid):
    return "%s.%s:%d" % (code, x["key"], rowid)


def _under(c, code, x, eid, folded, kind):
    if kind == "word":
        return None
    for (pid,) in c.execute("SELECT entry_id FROM related WHERE folded = ? AND sense_id IS NULL AND rel IN (%s) "
                            "AND entry_id != ? ORDER BY entry_id LIMIT 1" % ",".join("?" * len(_UNDER_RELS)),
                            (folded,) + _UNDER_RELS + (eid,)):
        return _id(code, x, pid)
    return None


_COLS = "id, word, folded, pos, kind, sound, hint, labels, page"


def _entry(c, row, code, x):
    """One row of `entry` as the contract's Entry (docs/glossing.md, "What `dict` gives"), with this file's extras:
    hint, labels (the entry's own), page, related [(rel, word)], source_name; per sense antonyms and `cited`
    (the examples with who wrote them and a translation where given)."""
    eid, word, folded, pos, kind, sound, hint, labels, page = row
    senses = []
    try:
        rows = c.execute("SELECT id, n, gloss, labels, gov FROM sense WHERE entry_id = ? ORDER BY n", (eid,)).fetchall()
    except sqlite3.OperationalError:            # a file of rules 1 has no `gov`: its row says Get it again
        rows = c.execute("SELECT id, n, gloss, labels, '' FROM sense WHERE entry_id = ? ORDER BY n", (eid,)).fetchall()
    # A SENSE'S RELATED WORDS BY ITS ENTRY, IN ONE QUERY (a0.8.7, eval-c's profile: 549 of one chunk's 618 seconds).
    # Files built before the related_sense index have none on sense_id, so "WHERE sense_id = ?" scanned the whole
    # table (752,867 rows in French) for every sense of every word.  Every file has related_entry, and a sense's
    # rows carry its entry's id (0 exceptions in every built file), so one query per entry serves the senses and the
    # entry alike, in the same order, on an old file as on a new one; nothing is written into an installed file.
    rel_of = {}
    for sid_, r, w in c.execute("SELECT sense_id, rel, word FROM related WHERE entry_id = ?", (eid,)):
        rel_of.setdefault(sid_, []).append((r, w))
    for sid, n, gloss, sl, gov in rows:
        gloss = unpoint(gloss)          # a file built before a0.8.7's turn 7 still holds Chinese's 仅按字面意思 senses
        if not gloss:
            continue
        cited = [{"text": t, "ref": r, "trans": tr} for t, r, tr in c.execute(
            "SELECT text, ref, trans FROM example WHERE sense_id = ? ORDER BY n", (sid,))]
        rel = rel_of.get(sid, [])
        senses.append({"n": n, "definition": gloss, "labels": tags(json.loads(sl)), "gov": gov,
                       "examples": [y["text"] for y in cited], "cited": cited,
                       "synonyms": [w for r, w in rel if r == "syn"], "antonyms": [w for r, w in rel if r == "ant"]})
    related = rel_of.get(None, [])
    prons = _prons(c, eid)
    prons = prons or ([sound] if sound else [])
    return {"id": _id(code, x, eid), "source": "%s.%s" % (code, x["key"]), "source_name": x.get("name") or x["key"],
            "headword": word, "pron": sound, "prons": prons, "hint": hint, "pos": pos, "kind": kind,
            "under": _under(c, code, x, eid, folded, kind), "labels": tags(json.loads(labels)), "page": page,
            "senses": senses, "related": related, **({"explained_in": x["explained_in"]} if x.get("explained_in")
                                                     else {})}


_PRONS = {}


def _prons(c, eid):
    """An entry's readings.  A file built before pron_entry has no index on pron: its table (11,449 rows in Chinese,
    the one edition that has it) is read once per connection instead of scanned per entry."""
    got = _PRONS.get(id(c))
    if got is None or got[0] is not c:
        try:
            indexed = any(r[1] == "pron_entry" for r in c.execute("PRAGMA index_list(pron)"))
            table = None
            if not indexed:
                table = {}
                for e, p in c.execute("SELECT entry_id, pron FROM pron ORDER BY entry_id, n"):
                    table.setdefault(e, []).append(p)
        except sqlite3.OperationalError:        # a file built before the table: its one reading
            indexed, table = False, {}
        got = _PRONS[id(c)] = (c, indexed, table)
    if got[1]:
        return [p for (p,) in c.execute("SELECT pron FROM pron WHERE entry_id = ? ORDER BY n", (eid,))]
    return list(got[2].get(eid, ()))


def _open(code, bilingual=None, written=None):
    """[(source, connection)] of every installed source of `code`, in the order declared (bilingual, written as in
    _all)."""
    out = []
    for x in _all(code, bilingual, written):
        c = _source_conn(code, x)
        if c is not None:
            out.append((x, c))
    return out


def stamp(code):
    """What the language's dictionaries are now, as a cache needs to know it: the (time, size) of its bilingual
    dictionary and of each own source, None where one is missing.  A cache made of their answers keeps it beside
    itself and empties when it changes -- a dictionary installed or rebuilt from Settings while the server runs."""
    import lookup
    out = [lookup._stamp(lookup.path_for(code))]
    for x in _all(code):
        try:
            st = os.stat(path_for("%s.%s" % (code, x["key"])))
            out.append((st.st_mtime_ns, st.st_size))
        except OSError:
            out.append(None)
    return tuple(out)


def available(code):
    """Can the language's own dictionary be read: one of its sources installed.  A variety's key ("ar-eg") is
    asked as itself (lib/glosslevels.py asks the base language after it)."""
    return bool(_open(code))


# ---- THE ORDER OF AN ENTRY'S SENSES (a0.8.7, turn 3).  Every source keeps its page's order (n); nothing in any of
# them ranks senses by use.  What some of them do say is a sense's LABEL: a field (medicine), a dialect (Cantonese),
# rarity, age.  usual_first reads those, and only those: the plain senses first, then the ones only a field speaks for,
# then a dialect's, the rare, the old -- each group in the page's order, none dropped.  A sense's rank is that of its
# furthest label; a label no list names is a FIELD (the long tail of every edition is topics in its own language:
# köyler, 職業, Plantas), unless it is one of the grammar and register words below.
PLAIN, FIELD, DIALECT, RARE, OLD = 0, 1, 2, 3, 4
_RANK_OLD = {
    "archaic", "obsolete", "outdated", "dated", "historical", "historic", "literary", "classical", "classical-chinese",
    "poetic", "archaism", "ancient", "uso letterario", "letterario", "antico", "arcaico", "obsoleto", "veraltet",
    "veraltend", "gehoben", "anticuado", "desusado", "antic", "arcaic", "arcaisme", "obsolet", "desusat", "històric",
    "literari", "eskimiş", "eski", "قدیم", "قدیمی", "کهن", "منسوخ", "ادبی", "شعر", "شاعرانه", "قديم", "مهجور", "古語", "文語",
    "古風", "文言", "在標準漢語中已棄用", "僅見於歷史詞典", "古", "書面語"}
_RANK_RARE = {"rare", "rarely", "uncommon", "nonce-word", "très rare", "extrêmement rare", "raro", "selten",
              "poco usado", "rar", "nadir", "کمیاب", "کم‌کاربرد", "نادر", "稀", "罕用"}
_RANK_DIALECT = {
    "dialectal", "dialect", "regional", "régionalisme", "dialetto", "dialettale", "toscano", "regionalismo",
    # Spanish, German, French, Italian, Turkish: a country's or a region's word
    "argentina", "chile", "mexico", "venezuela", "colombia", "uruguay", "honduras", "peru", "bolivia", "cuba",
    "el-salvador", "nicaragua", "ecuador", "america", "guatemala", "costa-rica", "paraguay", "puerto-rico",
    "dominican-republic", "panama", "andalusia", "aragon", "chiloé", "lunfardo", "spain", "rural",
    "austrian german", "swiss standard german", "north german", "south-german", "bavarian", "germany",
    "québec", "canada", "suisse", "belgique", "france", "louisiane", "afrique",
    # Catalan's dialects
    "valencià", "mallorquí", "alguerès", "central", "septentrional", "menorquí", "nord-occidental", "balear",
    "tortosí", "eivissenc", "occidental", "tarragoní", "pallarès", "andorra", "andorrà", "penedesenc", "gironí",
    "valencià septentrional", "rossellonès", "ribagorçà",
    # Chinese: a topolect's or a place's
    "cantonese", "min-nan", "hakka", "taiwanese", "hokkien", "teochew", "min-dong", "wu", "puxian-min", "xiang",
    "min-bei", "jin", "gan", "shanghai", "singapore", "taiwan", "mainland-china", "southwestern-mandarin", "huizhou",
    "香港", "澳門", "馬來西亞", "區域用語",
    # Arabic's, Persian's
    "عراقية", "مصرية", "شامية", "خليجية", "مغربية", "تونسية", "جزائرية", "سودانية", "يمنية", "عامية",
    "گویش", "محلی", "اصفهانی", "مشهدی", "بوشهری", "کازرونی", "همدانی", "سبزواری", "قزوینی", "شاهرودی", "یزدی",
    "تهرانی", "هراتی", "قهرودی", "پشتو", "بهاری"}
_RANK_PLAIN = {
    "figuratively", "figurative", "figurat", "figuradament", "metaphoric", "metonymically", "broadly", "especially",
    "especialment", "per extensió", "per antonomasia", "延伸", "literally", "analogy", "ellipsis", "idiomatic",
    "colloquial", "familiar", "familiare", "informal", "casual", "formal", "slang", "argot", "vulgar", "derogatory",
    "pejorative", "despectiu", "offensive", "impolite", "humorous", "jocular", "scherzoso", "par plaisanterie",
    "ironic", "ironico", "euphemistic", "emotional verstärkend", "popolare", "col·loquial", "umgangssprachlich,",
    "honorific", "尊敬語", "謙譲語", "neologism", "neologisme", "anglicism", "anglicisme", "forestierismo",
    "castellanisme", "castellanisme no normatiu", "abbreviation", "short-form", "onomatopoeic", "ideophonic",
    "transitive", "intransitive", "reflexive", "pronominal", "impersonal", "auxiliary", "auxiliary verb",
    "transitiu", "intransitiu", "partitiu", "noun", "adjective", "adj+nom", "attributive", "countable",
    "uncountable", "plural", "singular", "plural-only", "plural-normally", "no-plural", "masculine", "feminine",
    "invariable", "només singular", "masculí singular", "genitive", "dative", "accusative", "nominative", "present",
    "indicative", "usually", "general", "auch", "sonst", "meist singular", "plural selten", "hilfsverb haben",
    "valor ordinal", "ordinal", "cardinal", "i", "_", "mandarin", "flowery", "internet", "grammar",
    "کنایه", "مجاز", "گفتگو", "عامیانه", "گفتاری", "محاوره", "جمع", "دستور زبان",
    "غیررسمی", "غیرمؤدبانه", "توهین‌آمیز", "دشنام", "احترام‌آمیز", "طنز", "احوال‌پرسی",
    "متعد", "لازم", "حديث", "مجاز", "كناية", "مذكر", "مؤنث", "لا مفرد", "لا يثنى ولا يجمع", "مهين", "بذيء", "ضدان", "علمي"}


def _label_rank(label):
    k = (label or "").strip().lower()
    if not k:
        return PLAIN
    for rank, words in ((OLD, _RANK_OLD), (RARE, _RANK_RARE), (DIALECT, _RANK_DIALECT), (PLAIN, _RANK_PLAIN)):
        if k in words:
            return rank
    # Chinese: a topolect named as such (廈門話, 閩語, 粵語方言) or "mainly used in ..." (主要用於臺灣)
    if k.endswith(("話", "語", "方言")) and k not in ("ことわざ",) or k.startswith("主要用於"):
        return DIALECT
    return FIELD


def sense_rank(labels):
    """A sense's place in usual_first by its labels: PLAIN 0, FIELD 1, DIALECT 2, RARE 3, OLD 4 (its furthest)."""
    return max((_label_rank(x) for x in labels or ()), default=PLAIN)


def usual_first(entry):
    """`entry` (an Entry) with its senses re-ordered: plain ones first, then those only a field, a dialect, rarity
    or age speak for, each group in the page's order; every sense kept, its `n` its place on the page."""
    if not entry:
        return entry
    senses = sorted(entry.get("senses") or [], key=lambda s: (sense_rank(s.get("labels")), s.get("n", 0)))
    return dict(entry, senses=senses)


_usual_first = usual_first


def _usual_order(es, word):
    """usual_first's order of the entries themselves.  Each source and each way of being found (itself, a redirect,
    a form) stays where it is; inside one, the entry spelt as the word is written comes first (weg before Weg), then
    the page's order.  Homographs are not re-ranked by their number of senses: the readers of 60 words a language
    (turn 3) found it put avere the verb before the noun but 大家 "a noble family" before "everyone" and आज "vulture"
    before "today" -- the page's order is the better guess where it differs."""
    groups = []
    for i, e in enumerate(es):
        g = (e.get("source"), e.get("via"))
        if not groups or groups[-1][0] != g:
            groups.append((g, []))
        groups[-1][1].append((i, e))
    out = []
    for _g, xs in groups:
        xs.sort(key=lambda ie: (ie[1].get("headword") != word, ie[0]))
        out.extend(e for _i, e in xs)
    return out


def entries(code, word, *, via_forms=True, usual_first=False, quoted=False, token=None, bilingual=False,
            written=False):
    """See _entries_of; bilingual: the language's bilingual dictionary as one more source, after the declared ones
    (the Dictionary door's alone), its entries in its source's place, ids "<code>.bilingual:<row>"; written: the
    written database after those, ids "<code>.written-<gloss>:<id>", an id kept whatever the file's order
    (_written_sources; written="<gloss>" the one pair's file)."""
    own = _entries_of(code, word, via_forms=via_forms, usual_first=usual_first, quoted=quoted, token=token)
    if bilingual:
        own = own + _bilingual_entries(code, word, via_forms, usual_first, quoted, token)
    if written:
        # the others exactly as without the flag, then the written database's, found by the same resolver
        with _written_alone(written):
            own = own + _entries_of(code, word, via_forms=via_forms, usual_first=usual_first, quoted=quoted,
                                    token=token)
    return own


def _bilingual_entries(code, word, via_forms, usual_first, quoted, token):
    # the declared sources' entries exactly as without the flag (an order made over the whole list would move them),
    # then the bilingual dictionary's, found by the same resolver with it among the sources
    with _bilingual_too(True):
        return [e for e in _entries_of(code, word, via_forms=via_forms, usual_first=usual_first, quoted=quoted,
                                       token=token) if _is_bilingual_door_source(code, e.get("source"))]


def _is_bilingual_door_source(code, src):
    return any("%s.%s" % (code, x["key"]) == src for x in _bilingual_sources(code))


def _entries_of(code, word, *, via_forms=True, usual_first=False, quoted=False, token=None):
    """WHAT THE LANGUAGE'S OWN DICTIONARIES SAY OF `word`: [Entry] whose headword folds to `word`; where none, those
    of the page it redirects to; then, with via_forms, the lemmas `word` is a written form of.  Each carries `via`
    ("" : the word itself; "redirect"; "form", with `of` naming the lemma and `tags` the form's).  Every installed
    source, in the order declared; [] where none is here.  usual_first: each entry's senses as usual_first gives
    them (plain senses first; archaic, rare, dialect and field-only ones after, none dropped).

    A SOURCE NEVER DERIVED FROM ("derive": false on its record, whole_only: zh.moe, CC BY-ND 3.0 TW) is left out
    unless the caller says `quoted=True`: a caller that says nothing composes (a gloss, an equivalent, a sound, an
    agreement) and gets nothing of it (the coordinator's and core's ruling, 12-25).  quoted=True is for a caller
    that shows the entry WHOLE with its credit (the Dictionary door) or asks only whether a word has an entry and of
    which part of speech, which takes nothing of it (glossline's name check).

    token: the analyzer's Token over the word in the analysis of ITS SENTENCE, where the caller has one (the
    glossing's w["_token"]): the new lookup reads the word as the sentence does (resolve.in_sentence).  None, the
    Dictionary door's typed word: the bare word, as before."""
    import resolve
    # a word typed alone at the door: the analyzer's guess orders, never removes (resolve.alone, M6)
    with resolve.in_sentence(code, word, token), (resolve.alone() if quoted and token is None
                                                  else contextlib.nullcontext()):
        got = _entries(code, word, via_forms, usual_first)
    if quoted:
        # the door's own order under the new lookup (resolve.shown_order): the same entries, never the lexicon's
        return resolve.shown_order(code, word, got) if resolve.new_lookup(code) and not usual_first else got
    never = {"%s.%s" % (code, x["key"]) for x in _all(code) if x.get("derive") is False}
    return [e for e in got if e.get("source") not in never] if never else got


def _entries(code, word, via_forms, usual_first):
    if usual_first:
        return _usual_order([_usual_first(e) for e in _entries(code, word, via_forms, False)], word)
    import resolve
    if resolve.new_lookup(code):
        return _resolved(code, word, via_forms)
    out = []
    f = fold(word, code)
    if not f:
        return out
    for x, c in _open(code):
        if x.get("format") == "bilingual":
            out.extend(_bi_entries(c, code, x, word, via_forms))
            continue
        rows = c.execute("SELECT %s FROM entry WHERE folded = ? ORDER BY id" % _COLS, (f,)).fetchall()
        got = lowercase_first(word, [dict(_entry(c, r, code, x), via="") for r in rows], lambda e: e["headword"])
        if not got:
            for (t,) in c.execute("SELECT target FROM redirect WHERE folded = ?", (f,)).fetchall():
                for r in c.execute("SELECT %s FROM entry WHERE folded = ? ORDER BY id" % _COLS, (fold(t, code),)):
                    got.append(dict(_entry(c, r, code, x), via="redirect", of=t))
        if via_forms:
            seen = {g["id"] for g in got}
            for lemma, ftags in c.execute("SELECT lemma, tags FROM form WHERE folded = ?", (f,)).fetchall():
                for head in _form_heads(c, lemma):
                    for r in c.execute("SELECT %s FROM entry WHERE word = ? ORDER BY id" % _COLS, (head,)):
                        e = _entry(c, r, code, x)
                        if e["id"] not in seen:
                            seen.add(e["id"])
                            got.append(dict(e, via="form", of=head, tags=json.loads(ftags)))
        out.extend(got)
    return out


# THE READER THROUGH THE ONE RESOLVER (resolve.new_lookup(code): a person's choice per language, off by default): each own source's candidates, as Entries with
# `via` naming the step ("" as written or by the fold, "redirect", "form", and the resolver's own: "variant",
# "analyzer", "peel", "pointer") and `of` the word the step went through; `how` the resolver's whole account.
_VIA = {"as-written": "", "spelling": "", "redirect": "redirect", "form-row": "form", "bilingual-form": "form"}


_THE_WORD_ITSELF = ("as-written", "spelling", "redirect", "variant")


def _resolved(code, word, via_forms):
    import resolve
    own = ["%s.%s" % (code, x["key"]) for x, _c in _open(code)]
    out = []
    for cd in resolve.find(code, word, sources=own, forms_too=via_forms):
        # as written: the word itself in any of its spellings -- the form, its fold, its redirects (a page sending to
        # several, labelled), its variants (zh 你们 -> 你們) -- never a form row, the analyzer's lemma or the peel
        if not via_forms and cd["how"][-1]["step"] not in _THE_WORD_ITSELF:
            continue
        e = entry(code, cd["id"])
        if e is None:
            continue
        last = cd["how"][-1]
        e["via"] = _VIA.get(last["step"], last["step"])
        if e["via"]:
            e["of"] = cd["headword"]
        if e["via"] == "form":
            e["tags"] = list(cd.get("tags") or ())      # the form row's grammar, which the door shows
        e["how"] = cd["how"]
        out.append(e)
    return out


# A FORM OF A FORM (a0.8.7): a form row's lemma may itself be only a form -- German bereitstehenden names
# bereitstehend, which is a form of bereitstehen and no entry: 124,459 of the German own dictionary's 813,532 form
# rows -- and is followed to the words that are entries, a few steps at most and never round a loop.
_FORM_STEPS = 4


def _form_heads(c, lemma):
    """The entries' words a form row's `lemma` leads to: itself where it is an entry, else the lemmas of its own form
    rows, followed (at most _FORM_STEPS, each word once)."""
    heads, seen, todo = [], {lemma}, [lemma]
    for _step in range(_FORM_STEPS):
        nxt = []
        for w in todo:
            if c.execute("SELECT 1 FROM entry WHERE word = ? LIMIT 1", (w,)).fetchone():
                heads.append(w)
                continue
            for (l2,) in c.execute("SELECT lemma FROM form WHERE form = ?", (w,)).fetchall():
                if l2 not in seen:
                    seen.add(l2)
                    nxt.append(l2)
        if not nxt:
            break
        todo = nxt
    return heads


def entry(code, eid, *, usual_first=False):
    """The Entry of id "fa.wiktionary:1234" (as entries and multiword give it), or None; usual_first as in entries.
    An id of the bilingual dictionary read as a door source ("fa.bilingual:12") is read too."""
    if usual_first:
        return _usual_first(entry(code, eid))
    src, _, row = (eid or "").rpartition(":")
    c_, _, key = src.partition(".")
    if not row.isdigit() or c_ not in (code, code.split("-")[0]):
        return None
    for x, c in _open(c_, key.startswith("bilingual") or None, True if _written_name(key) else None):
        if x["key"] == key and x.get("format") == "bilingual":
            r = c.execute("SELECT %s FROM entry WHERE id = ?" % _BI_COLS, (int(row),)).fetchone()
            return dict(_bi_entry(c, r, c_, x), via="") if r else None
        if x["key"] == key:
            r = c.execute("SELECT %s FROM entry WHERE id = ?" % _COLS, (int(row),)).fetchone()
            return dict(_entry(c, r, c_, x), via="") if r else None
    return None


def unsorted(code, word):
    """The English words a translations section lists for this page, in its order, from every installed source that
    kept them (wikiparse.UNSORTED, off): the lowest trust there is, below every rung -- a WITNESS that may confirm a
    word the sentence's own translation uses for a chunk, never a meaning given (a0.8.7).  [] where none is kept."""
    f, out = fold(word, code), []
    for _x, c in _open(code):
        try:
            rows = c.execute("SELECT word FROM unsorted WHERE folded = ? ORDER BY page, n", (f,)).fetchall()
        except sqlite3.Error:                   # a file built without the lists: no table
            continue
        out += [w for (w,) in rows if w not in out]
    return out


def multiword(code):
    """Every entry of more than one word, in every installed source: an iterator of (id, headword, kind) -- the
    units lane matches these over a sentence (`units` finds them from one of their words instead)."""
    for x, c in _open(code):
        if x.get("format") == "bilingual":
            for eid, word, pos in c.execute("SELECT id, headword, pos FROM entry WHERE headword LIKE '% %' ORDER BY id"):
                yield _id(code, x, eid), word, _bi_kind(word, pos)
            continue
        for eid, word, kind in c.execute("SELECT DISTINCT e.id, e.word, e.kind FROM entry e JOIN part p "
                                         "ON p.entry_id = e.id WHERE p.n = 1 ORDER BY e.id"):
            yield _id(code, x, eid), word, kind


def starting(code, text, limit=20, bilingual=False, written=False):
    """See _starting_of; bilingual, written as in entries."""
    own = _starting_of(code, text, limit)
    if bilingual:
        # the declared sources' headwords as without the flag, then the bilingual dictionary's (at most `limit`)
        with _bilingual_too(True):
            own = own + [x for x in _starting_of(code, text, limit * 2 + len(own))
                         if _is_bilingual_door_source(code, x.get("source"))][:limit]
    if written:
        with _written_alone(written):
            own = own + _starting_of(code, text, limit)
    return own


def _starting_of(code, text, limit=20):
    """The headwords whose folded form begins with `text` folded (the Dictionary door's search), over every installed
    source in the order declared, shortest first (among a window of the index's first matches): [{"id", "headword", "kind", "pos", "source"}], at most `limit`.  A
    source read as bilingual (format "bilingual") is matched on its headword as written."""
    f = fold(text, code)
    if not f or limit <= 0:
        return []
    got = []
    # the index's order, a window of it, then by length: the shortest of the first matches (exact in a moment over a
    # million headwords; a prefix with more matches than the window gives the shortest among its first ones)
    window = max(limit * 10, 200)
    for order, (x, c) in enumerate(_open(code)):
        if x.get("format") == "bilingual":
            w = unicodedata.normalize("NFC", text or "").strip()
            rows = [(eid, h, _bi_kind(h, pos), pos, h) for eid, h, pos in c.execute(
                "SELECT id, headword, pos FROM entry WHERE headword >= ? AND headword < ? "
                "ORDER BY headword LIMIT ?", (w, w + "\uffff", window))]
        else:
            # the window from the index alone (id and folded), the rows only for the shortest
            ids = c.execute("SELECT id, folded FROM entry INDEXED BY entry_folded WHERE folded >= ? AND folded < ? "
                            "ORDER BY folded LIMIT ?", (f, f + "\uffff", window)).fetchall()
            ids = sorted(ids, key=lambda r: (len(r[1]), r[1], r[0]))[:limit]
            rows = [c.execute("SELECT id, word, kind, pos, folded FROM entry WHERE id = ?", (i,)).fetchone()
                    for i, _f in ids]
        for eid, h, kind, pos, folded in rows:
            got.append((len(folded), order, folded, eid,
                        {"id": _id(code, x, eid), "headword": h, "kind": kind, "pos": pos,
                         "source": "%s.%s" % (code, x["key"])}))
    got.sort(key=lambda t: t[:4])
    return [t[4] for t in got[:limit]]


def units(code, word, bilingual=False, written=False):
    """See _units_of; bilingual as in entries (the bilingual dictionary's file has no index of words: it adds
    nothing here, multiword() lists its entries of several words); written as in entries: its units after the
    others'."""
    with _bilingual_too(bilingual):
        own = _units_of(code, word)
    if written:
        with _written_alone(written):
            own = own + _units_of(code, word)
    return own


def _units_of(code, word):
    """Every entry of more than one word that holds `word` (folded), in every installed source: [{"id", "headword",
    "kind", "pos", "n" (where the word stands in it), "source"}]."""
    out = []
    f = fold(word, code)
    if not f:
        return out
    for x, c in _open(code):
        if x.get("format") == "bilingual":
            continue                     # no index of words in the dictionary's file: multiword() lists them
        for eid, n, w, kind, pos in c.execute(
                "SELECT e.id, p.n, e.word, e.kind, e.pos FROM part p JOIN entry e ON e.id = p.entry_id "
                "WHERE p.folded = ? ORDER BY e.id", (f,)):
            if any(u["id"] == _id(code, x, eid) for u in out):
                continue                 # señor ... señor: the entry once, where the word first stands
            out.append({"id": _id(code, x, eid), "headword": w, "kind": kind, "pos": pos, "n": n,
                        "source": "%s.%s" % (code, x["key"])})
    return out


# ---------------------------------------------------------------- the bilingual dictionary read as the own

_BI_COLS = "id, headword, ipa, reading, pos, sense, sense_tags"


def _bi_kind(word, pos):
    if pos in ("proverb",):
        return "proverb"
    if pos in ("idiom",):
        return "idiom"
    return "phrase" if " " in word.strip() else "word"


def _bi_entry(c, row, code, x):
    """A row of the dictionary's file (lib/getdict.py's tables) as an Entry: its senses a line each, their tags
    the labels, its examples by sense; it holds no synonyms by sense and no idioms listed under a word."""
    eid, head, ipa, reading, pos, sense, stags = row
    lines, tags_ = (sense or "").split("\n"), (stags or "").split("\n")
    ex = {}
    for n, text, ref, trans in c.execute("SELECT sense, text, ref, trans FROM example WHERE entry_id = ? "
                                         "ORDER BY rowid", (eid,)):
        ex.setdefault(n, []).append({"text": text, "ref": ref, "trans": trans})
    senses = []
    for n, g in enumerate(lines):
        g = unpoint(g)                  # "Used other than figuratively or idiomatically: see live, in": no sense
        if not g.strip():
            continue
        cited = ex.get(n, [])[:EXAMPLES_PER_SENSE]
        labs = [t.strip() for t in (tags_[n] if n < len(tags_) else "").split(",") if t.strip()]
        senses.append({"n": n, "definition": g.strip(), "labels": tags(labs), "gov": "",
                       "examples": [y["text"] for y in cited], "cited": cited, "synonyms": [], "antonyms": []})
    return {"id": _id(code, x, eid), "source": "%s.%s" % (code, x["key"]), "source_name": x["name"],
            "headword": head, "pron": ipa or reading or "", "prons": [ipa or reading] if (ipa or reading) else [],
            "hint": "", "pos": pos, "kind": _bi_kind(head, pos),
            "under": None, "labels": [], "page": head, "senses": senses, "related": []}


def _bi_entries(c, code, x, word, via_forms):
    w = unicodedata.normalize("NFC", word or "").strip()
    asked = list(dict.fromkeys([w, w.lower(), w[:1].upper() + w[1:].lower()]))
    got, seen = [], set()
    for r in c.execute("SELECT %s FROM entry WHERE headword IN (%s) ORDER BY id" % (_BI_COLS, ",".join("?" * len(asked))),
                       asked):
        seen.add(r[0])
        got.append(dict(_bi_entry(c, r, code, x), via=""))
    got = [e for e in got if e["senses"]]           # a page that only points at its parts has no sense of its own
    got = lowercase_first(w, got, lambda e: e["headword"])
    if via_forms:
        for eid, note in c.execute("SELECT entry_id, note FROM form WHERE form IN (%s)" % ",".join("?" * len(asked)),
                                   asked).fetchall():
            if eid in seen:
                continue
            seen.add(eid)
            r = c.execute("SELECT %s FROM entry WHERE id = ?" % _BI_COLS, (eid,)).fetchone()
            if r:
                e = _bi_entry(c, r, code, x)
                if e["senses"]:
                    got.append(dict(e, via="form", of=r[1], tags=[note] if note else []))
    return got


# ---------------------------------------------------------------- the download (lib/download.py's interface)

def about(key):
    """{"have", "available", "name", "what", "key", "download", "size", "entries", "senses", "built", "revision",
    "older", "yield"} -- what the page says of the source."""
    code, x = declared(key)
    if not x:
        return {"have": False, "available": False}
    out = {"have": False, "available": True, "name": x.get("name") or x["key"], "what": x.get("what") or "",
           "key": "%s.%s" % (code, x["key"]), "download": x.get("size") or 0}
    p = path_for(key)
    c = _source_conn(code, x) if _is_written(x) else _conn(p)
    if c is None:
        return out
    meta = dict(c.execute("SELECT key, value FROM meta").fetchall())
    try:
        size = os.path.getsize(p)
    except OSError:
        size = 0
    num = lambda k: int(meta.get(k) or 0)                     # noqa: E731
    out.update({"have": True, "size": size, "entries": num("entries"), "senses": num("senses"),
                "idioms": num("idioms") + num("proverbs"), "compounds": num("compounds"), "sounds": num("sounds"),
                "built": meta.get("built", ""), "revision": meta.get("revision", ""),
                "older": num("rules") < rules_for(meta.get("format")) or bool(madeof.changed(
                    meta.get(madeof.KEY), madeof.own(code, recipe_of(code, x)))),
                "yield": json.loads(meta["yield"]) if meta.get("yield") else None})
    return out


def _agent():
    try:
        import project
        import version
        return project.agent(version.VERSION)
    except Exception:                                          # noqa: BLE001 -- a courtesy header, never a fault
        return "Parseh"


def _dump_url(x, rev):
    base = x.get("base") or "https://dumps.wikimedia.org"
    if x.get("format") == "wikidata-lexemes":
        return "%s/%s/%s/wikidata-%s-lexemes.json.bz2" % (base, x["dump"], rev, rev)
    return "%s/%s/%s/%s-%s-pages-articles.xml.bz2" % (base, x["dump"], rev, x["dump"], rev)


def _newest_dump(x, timeout=60):
    """(revision, url, size, sha1) of the newest finished dump of the edition, from Wikimedia's own index and its
    dumpstatus.json; None where it cannot be read."""
    base = x.get("base") or "https://dumps.wikimedia.org"
    hdr = {"User-Agent": _agent()}
    try:
        with urllib.request.urlopen(urllib.request.Request("%s/%s/" % (base, x["dump"]), headers=hdr),
                                    timeout=timeout) as r:
            dates = sorted(set(re.findall(r'href="(\d{8})/"', r.read().decode("utf-8", "replace"))), reverse=True)
        if x.get("format") == "wikidata-lexemes":
            # Wikidata's entity dumps: a folder a dump, its SHA-1s in wikidata-<date>-sha1sums.txt
            for d in dates[:8]:
                try:
                    with urllib.request.urlopen(urllib.request.Request(
                            "%s/%s/%s/wikidata-%s-sha1sums.txt" % (base, x["dump"], d, d), headers=hdr),
                            timeout=timeout) as r:
                        sums = r.read().decode("utf-8", "replace")
                except urllib.error.HTTPError:
                    continue
                m = re.search(r"^([0-9a-f]{40})\s+wikidata-%s-lexemes\.json\.bz2\s*$" % d, sums, re.M)
                if m:
                    url = _dump_url(x, d)
                    return d, url, download.probe(url, headers=hdr), m.group(1)
            return None
        for d in dates[:6]:
            with urllib.request.urlopen(urllib.request.Request(
                    "%s/%s/%s/dumpstatus.json" % (base, x["dump"], d), headers=hdr), timeout=timeout) as r:
                job = json.load(r).get("jobs", {}).get("articlesdump", {})
            if job.get("status") != "done":
                continue
            for name, f in (job.get("files") or {}).items():
                if name.endswith("-pages-articles.xml.bz2"):
                    return d, base + f["url"], int(f["size"]), f.get("sha1")
    except (urllib.error.URLError, OSError, ValueError, KeyError):
        return None
    return None


def plan(key, *, probe=True):
    """What build(key) costs: the declared (measured) size of the download, less what of it is here; the built file
    as measured (`kept`); the peak is the two together."""
    _code, x = declared(key)
    if not x:
        return download.plan(None)
    dest = _download(key)
    size = int(x.get("size") or 0) or None
    measured = size is not None
    if size is None and probe and x.get("url"):
        size = download.probe(x["url"], headers={"User-Agent": _agent()})
    have = size if (size and os.path.isfile(dest)) else download.leftover(dest)
    kept = int(x.get("kept") or 0) or None
    return download.plan(size, measured=measured, kept=kept, have=have)


def _sha1(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _fetch(key, x, say, progress, cancel, timeout):
    """Fetch the source's file to its download path; -> (revision, url, sha256)."""
    dest = _download(key)
    hdr = {"User-Agent": _agent()}
    name = x.get("name") or x["key"]

    def get(url, size, sha256=None):
        try:
            download.fetch(url, dest, say=say, progress=progress, cancel=cancel, sha256=sha256, headers=hdr,
                           size=size, timeout=timeout)
        except download.Mismatch:
            raise SystemExit("%s is not the file Parseh knows (it has changed at its source): nothing was "
                             "installed" % name)
        except (download.Cancelled, SystemExit):
            raise
        except urllib.error.HTTPError:
            raise
        except OSError as e:
            raise SystemExit("could not download %s (%s). What came is kept: the next try carries on from there."
                             % (name, e))

    if x.get("format") in ("wikimedia-dump", "wikidata-lexemes"):
        rev = x.get("revision") or ""
        if os.path.isfile(dest):
            return rev, _dump_url(x, rev), download.digest(dest)
        try:
            get(_dump_url(x, rev), int(x.get("size") or 0) or None, x.get("sha256"))
            return rev, _dump_url(x, rev), x.get("sha256") or download.digest(dest)
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise SystemExit("could not download %s (%s)" % (name, e))
        # THE PINNED DATE IS GONE (Wikimedia keeps a few months of dumps): the newest finished one, checked against
        # the SHA-1 Wikimedia publishes for it
        say("  the dump of %s is no longer served: taking the newest one" % rev)
        newest = _newest_dump(x, timeout=timeout)
        if newest is None:
            raise SystemExit("could not find a dump of %s at Wikimedia" % name)
        rev, url, size, sha1 = newest
        try:
            get(url, size)
        except urllib.error.HTTPError as e:
            raise SystemExit("could not download %s (%s)" % (name, e))
        if sha1 and _sha1(dest) != sha1:
            os.unlink(dest)
            raise SystemExit("%s is not the file Wikimedia says it published: nothing was installed" % name)
        return rev, url, download.digest(dest)
    url = x["url"]
    if not os.path.isfile(dest):
        try:
            # pinned where a digest is declared (KeNet at a commit); kaikki's weekly extract is not
            get(url, int(x.get("size") or 0) or None, x.get("sha256"))
        except urllib.error.HTTPError as e:
            raise SystemExit("could not download %s (%s)" % (name, e))
    return x.get("revision") or "", url, download.digest(dest)


def build(key, say=print, progress=None, cancel=None, *, src=None, out=None, keep=False, timeout=120):
    """Fetch the source (or read `src`, a file already here), turn it into dict/<code>.own.<key>.db -- whole or not
    at all: built beside the old file and moved over it.  `out` writes elsewhere (a test, a trial).  `keep` keeps
    the download (the cache of a trial); it is removed otherwise."""
    code, x = declared(key)
    if not x:
        raise SystemExit("Parseh knows no dictionary in its own language called %r" % key)
    os.makedirs(_dict_dir(), exist_ok=True)
    say("  %s" % (x.get("name") or x["key"]))
    if src is None:
        rev, url, sha = _fetch(key, x, say, progress, cancel, timeout)
        path = _download(key)
    else:
        rev = x.get("revision") or ""
        url = _dump_url(x, rev) if x.get("format") in ("wikimedia-dump", "wikidata-lexemes") else x.get("url") or ""
        path, sha = src, download.digest(src)
    target = os.path.abspath(out) if out else path_for(key)
    part = target + ".part"
    if os.path.exists(part):
        os.unlink(part)
    size = os.path.getsize(path)
    meter = download.Meter(progress, cancel, total=size)
    w = Writer(part, code)
    try:
        if x.get("format") == "kaikki-native":
            seen = read_kaikki(path, code, w, meter=meter, size=size)
            yld = {"records": seen["records"], "of_language": seen["of_language"]}
        elif x.get("format") == "wordnet-lmf":
            yld = read_wordnet(path, code, w, meter=meter, size=size)
        elif x.get("format") == "wikidata-lexemes":
            yld = read_lexemes(path, code, x["language"], w, meter=meter, size=size)
        elif x.get("format") == "moe-revised":
            yld = read_moe(path, code, w, meter=meter, size=size)
        elif x.get("format") == "wikimedia-dump":
            import wikiparse
            yld = wikiparse.read_dump(path, code, recipe_of(code, x), w, meter=meter,
                                      size=size)
        else:
            raise SystemExit("Parseh cannot read a dictionary of the form %r" % x.get("format"))
        if not w.count["entries"]:
            raise SystemExit("%s holds no entries Parseh can read" % (x.get("name") or x["key"]))
        cr = x.get("credit") or {}
        w.close({"name": x.get("name") or "", "source": cr.get("by", ""), "licence": cr.get("licence", ""),
                 "url": url, "revision": rev, "sha256": sha, "built": time.strftime("%Y-%m-%d"),
                 "rules": str(rules_for(x.get("format"))), "language": code, "format": x.get("format"),
                 madeof.KEY: json.dumps(madeof.own(code, recipe_of(code, x)), sort_keys=True),
                 "yield": json.dumps(yld, ensure_ascii=False)})
        os.replace(part, target)
    except BaseException:
        try:
            w.c.close()
        except Exception:                                      # noqa: BLE001
            pass
        if os.path.exists(part):
            os.unlink(part)
        raise
    if src is None and not keep and os.path.isfile(path):
        os.unlink(path)
    meter.end()
    say("  %s entries, %s senses, %.1f MB" % (w.count["entries"], w.count["senses"], os.path.getsize(target) / 1e6))
    return target


def remove(key):
    """Take the source off disk (and what a Stop left of its download).  -> whether there was one."""
    gone = False
    for p in (path_for(key), _download(key), path_for(key) + ".part"):
        if os.path.isfile(p):
            os.unlink(p)
            gone = True
    download.discard(_download(key))
    return gone


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="Build a dictionary in its own language (dict/<code>.own.<key>.db).")
    ap.add_argument("key", help="fa.wiktionary, tr.wiktionary, it.wiktionary ...")
    ap.add_argument("--from", dest="src", help="a download already here")
    ap.add_argument("--out", help="write here instead of dict/")
    ap.add_argument("--keep", action="store_true", help="keep the download")
    a = ap.parse_args(argv)
    build(a.key, src=a.src, out=a.out, keep=a.keep)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
