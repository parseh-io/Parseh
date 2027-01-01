# SPDX-License-Identifier: GPL-3.0-or-later
"""THE ONE RESOLVER (a0.8.7, the owner's order of 12-25): a written form of language X -> the entries it may belong
to, in every dictionary of X, bilingual and own, each with HOW it was found.

    find(code, form, *, sources=None, variety=None, analyze=True) -> [Candidate]
    unit(code, words, *, sources=None)                             -> [Candidate]   (a phrase whose parts resolve)

A Candidate is {"source", "id", "headword", "how": [{"step", "detail"}], "depth"}: `source` is the language's code
for the engine's bilingual dictionary (lib/dict/<code>.db) or an own source's key ("fa.wiktionary"); `id` is that
source's entry id (owndict's "fa.wiktionary:12", the bilingual one's row id).  `how` is in words a page may show.

THE STEPS, shallowest first, and which of them guess:
  depth 0  as-written: the form itself, through the language's fold (letters.fold where lib/letters.py is in, and
           the file's own `folded` column, which owndict.fold made); "spelling" where only the fold matched;
           a page's redirect.                                                        -- does not guess
  depth 1  variant: letters.variants(code, form), each spelling with its why          -- does not guess
  depth 2  form-row: the source's own form table (German bereitstehenden -> bereitstehen); bilingual-form: the
           engine dictionary's form row of the word, its headword looked for here     -- does not guess
  depth 3  analyzer: the installed analyzer's lemma (lib/analyzer.py), where one is    -- does not guess
  depth 4  peel: lookup's own affix and join rules (lookup._routes)                    -- GUESSES
  pointer: an entry found at any depth whose sense only points ("جِ قانون", "मुख्य दे॰ X") also yields the entry
           named, step "pointer", at the same depth; the pointing entry stays a candidate with its own line.
EACH SOURCE ANSWERS IN ITS OWN RIGHT: the steps that do not guess are tried for every source to its own first hit,
and find() returns each source's shallowest candidates (a caller that wants one answer takes the shallowest of all).
THE GUESS IS LANGUAGE-WIDE: no source is peeled for a form that ANY dictionary of the language holds at depths 0-2
(آسان is a word; it is never آس with an ending).

The language differences are data: the fold in lib/letters.json (core's, read through lib/letters.py), the affix
rules in lib/lang/<code>.lookup.json (lookup's), the pointers in lib/lang/<code>.ownwiki.json ("pointers")."""
import contextlib
import json
import threading
import os
import re
import sqlite3
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import langfile                 # noqa: E402
import languages                # noqa: E402
import lookup                   # noqa: E402
import owndict                  # noqa: E402

try:                            # lib/letters.py is core's; until it lands the fold is the identity, no variants
    import letters              # noqa: E402
except ImportError:             # pragma: no cover
    letters = None

# WHICH LOOKUP owndict.entries takes, PER LANGUAGE (the owner's ruling of 12-25: the new one is a person's choice,
# so nothing is lost either way): the person's choice in Settings (prefs dict_lookup:<code>), else the language's
# default (its registry row's "new_lookup": in a0.8.7 fr, ca, it, de on, tr
# "with analyzer", es, fa, ar, hi, zh, ja off; docs/lookup-by-language.md).  OWN_READER forces it for every
# language -- True or False, for a test or a tool -- and None (the default) leaves it to the language.
OWN_READER = None
_FORCED = {}
# ONE REQUEST'S OWN ASK (lib/lookupboth.asked): a page that asks what the other lookup finds, for its own thread
# alone -- never _FORCED's, which every thread reads, so a gloss written meanwhile reads the choice as ever
_ASKED = threading.local()


def new_lookup(code):
    """Does owndict.entries take the new lookup (through find) for `code`?  (See OWN_READER.)"""
    base = (code or "").split("-")[0].split(".")[0]
    _ASKED.read = True               # this answer read the choice (lib/lookupboth.answer)
    if base in getattr(_ASKED, "codes", {}):
        return _ASKED.codes[base]
    if base in _FORCED:
        return _FORCED[base]
    if OWN_READER is not None:
        return bool(OWN_READER)
    try:
        import prefs
        chose = prefs.lookup_choice(base)
    except Exception:           # noqa: BLE001
        chose = ""
    if chose in ("new", "established"):
        return chose == "new"
    return default_lookup(base) == "new"          # none chosen, or "both": one reading is the row's default


def panel_new(code):
    """Does the translation dictionary's look-up of ONE WORD (lookup._resolve) take the new lookup here?  Only within
    a page's answer (lookupboth.panel: a book's and a video's panel, the app's sheet, the Words door) -- never for the
    glossing engine or the Words builder, whose reading of that dictionary stays as it was -- and by the same choice:
    the person's, else the row's default, which a row may hold back for this answer ("new_lookup_panel": false)."""
    if not getattr(_ASKED, "panel", False):
        return False
    base = (code or "").split("-")[0].split(".")[0]
    _ASKED.read = True
    if base in getattr(_ASKED, "codes", {}):
        return _ASKED.codes[base]
    try:
        import prefs
        chose = prefs.lookup_choice(base)
    except Exception:           # noqa: BLE001
        chose = ""
    if chose in ("new", "established"):
        return chose == "new"
    return panel_default(base) == "new"


def panel_default(code):
    """The default of a page's single-word answer (panel_new with none chosen, or "both"): the row's, unless the row
    holds it back ("new_lookup_panel": false) -> "established"."""
    L = languages.LANGS.get((code or "").split("-")[0].split(".")[0])
    if L is not None and not getattr(L, "new_lookup_panel", True):
        return "established"
    return default_lookup(code)


def default_lookup(code):
    """The language's default, by its row: "new", "established", or -- a row "with analyzer" whose analyzer is not
    installed -- "established" too.  default_rule(code) says which rule it is ("on", "off", "with analyzer")."""
    base = (code or "").split("-")[0].split(".")[0]
    L = languages.LANGS.get(base)
    if L is None or not getattr(L, "new_lookup", False):
        return "established"
    if getattr(L, "new_lookup_needs_analyzer", False):
        try:
            import analyzer
            return "new" if analyzer.available(base) else "established"
        except Exception:       # noqa: BLE001
            return "established"
    return "new"


def default_rule(code):
    """The rule of the language's row: "on", "off", or "with analyzer" (on only where its analyzer is installed)."""
    L = languages.LANGS.get((code or "").split("-")[0].split(".")[0])
    if L is None or not getattr(L, "new_lookup", False):
        return "off"
    return "with analyzer" if getattr(L, "new_lookup_needs_analyzer", False) else "on"


class reader:
    """with resolve.reader("fa", True): the new lookup for that language alone, whatever is chosen (the tools)."""

    def __init__(self, code, on):
        self.code, self.on = (code or "").split("-")[0], bool(on)

    def __enter__(self):
        self.was = _FORCED.get(self.code, None)
        _FORCED[self.code] = self.on
        return self

    def __exit__(self, *exc):
        if self.was is None:
            _FORCED.pop(self.code, None)
        else:
            _FORCED[self.code] = self.was

AS_WRITTEN, VARIANT, FORM, ANALYZER, PEEL = 0, 1, 2, 3, 4
HERE = os.path.dirname(os.path.abspath(__file__))


def _fold(code, word):
    w = letters.fold(code, word) if letters is not None else word
    return owndict.fold(w, code)


def _variants(code, word):
    return list(letters.variants(code, word)) if letters is not None else []


_POINTERS = {}


def pointers(code):
    """The language's pointer patterns, [(compiled, why, whole)], from lib/lang/<code>.ownwiki.json's and
    <code>.lookup.json's "pointers": each
    a regular expression with a group `to` naming the entry pointed at, matched at the start of a sense;
    `whole`: only where every sense of the entry is a pointer."""
    base = code.split("-")[0]
    if base not in _POINTERS:
        out = []
        # the recipe's (a dictionary built from the dump) and the language's lookup rules' (M43: Turkish, whose
        # Wiktionary comes from kaikki and has no recipe: "geçme sözcüğünün ayrılma tekil çekimi")
        for name in ("%s.ownwiki.json" % base, "%s.lookup.json" % base):
            p = os.path.join(HERE, "lang", name)
            for r in langfile.rows(langfile.read(p), "pointers", p):
                out.append((re.compile(r["pattern"]), r["why"], bool(r.get("whole"))))
        _POINTERS[base] = out
    return _POINTERS[base]


_DERIVED = {}


def derived(code):
    """The language's derived heads, from lib/lang/<code>.lookup.json's "derived": [{"ends", "add", "label"}] -- a
    head that ends in `ends` and whose spelling + `add` is an entry of the same source (Turkish olma -> olmak) gives
    that entry FIRST, with the label ("a verbal noun of {to}"), and keeps its own after it (the coordinator's ruling
    4, 12-25: where both the verbal noun and the verb exist, the verb is preferred).  A class, never a word list."""
    base = code.split("-")[0]
    if base not in _DERIVED:
        p = os.path.join(HERE, "lang", "%s.lookup.json" % base)
        _DERIVED[base] = langfile.rows(langfile.read(p), "derived", p)
    return _DERIVED[base]


def _derived(code, key, kind, x, c, cands):
    """The entries the found heads derive from, each put before the head it derives (see derived())."""
    rows = derived(code) if kind != "engine" else []
    if not rows:
        return cands
    out, seen = [], {cd["id"] for cd in cands}
    for cd in cands:
        h = cd["headword"] or ""
        for r in rows:
            if h.endswith(r["ends"]) and len(h) > len(r["ends"]):
                to = h + r.get("add", "")
                for v in _written(code, key, kind, x, c, to, []):
                    if v["id"] not in seen and v["headword"] == to:
                        seen.add(v["id"])
                        out.append(dict(v, depth=cd["depth"],
                                        how=cd["how"] + [_step("derived", r["label"].replace("{to}", to))]))
                break
        out.append(cd)
    return out


# ---------------------------------------------------------------- the sources

def _sources(code, sources):
    """[(key, kind, x, connection)]: the engine's bilingual dictionary (key = code) and every installed own source,
    in the order declared; `sources` keeps only the keys named."""
    out = []
    c = None
    try:
        c = lookup._conn(code) if lookup.available(code) else None
    except Exception:           # noqa: BLE001  no bilingual dictionary: the own ones answer alone
        c = None
    if c is not None:
        out.append((code, "engine", None, c))
    for x, oc in owndict._open(code):
        key = "%s.%s" % (code, x["key"])
        out.append((key, "bilingual-own" if x.get("format") == "bilingual" else "own", x, oc))
    if sources is not None:
        out = [s for s in out if s[0] in sources]
    return out


def _engine_heads(c, word):
    """The dictionary's pages of `word`; a simplified Chinese word's traditional pages are its own too (后: 後)."""
    import lookup
    own = [(eid, h) for eid, h in c.execute("SELECT id, headword FROM entry WHERE headword = ? ORDER BY id", (word,))]
    twins = [(h["entry"], h["headword"]) for h in lookup.headwords(lookup._code_of(c), word)
             if h["entry"] in lookup.twin_entries(c, word)] if lookup.twin_entries(c, word) else []
    return twins + own if word in (lookup._twin_first(lookup._code_of(c)) or ()) else own + twins


_ONLY_A_SPELLING = r"(?i)(?:|canonical|alternative(?: spelling| form)?)"     # a bilingual form row's note: no form


def _engine_form_heads(c, word):
    return [(eid, h, note) for eid, h, note in c.execute(
        "SELECT e.id, e.headword, x.note FROM form x JOIN entry e ON e.id = x.entry_id WHERE x.form = ? "
        "ORDER BY e.id", (word,))]


def _own_rows(c, folded):
    return c.execute("SELECT id, word FROM entry WHERE folded = ? ORDER BY id", (folded,)).fetchall()


# the own dictionaries' parts of speech in the engine dictionaries' words, which the affix rules are written in
_POS_AS_ENGINE = {"propn": "name", "adp": "prep", "cconj": "conj", "sconj": "conj"}


def _pos_of(kind, c, cd, engine):
    """A candidate's part of speech, in the engine dictionaries' words: its own entry's; where that says none, the
    engine dictionary's entry of the same headword (the first); else ''."""
    pos = ""
    try:
        if kind == "engine":
            row = c.execute("SELECT pos FROM entry WHERE id = ?", (cd["id"],)).fetchone()
        elif kind == "own":
            row = c.execute("SELECT pos FROM entry WHERE id = ?", (int(str(cd["id"]).rsplit(":", 1)[1]),)).fetchone()
        else:
            row = None
        pos = _POS_AS_ENGINE.get((row or ("",))[0] or "", (row or ("",))[0] or "")
    except (sqlite3.Error, ValueError, IndexError):
        pos = ""
    if not pos and engine is not None:
        row = engine.execute("SELECT pos FROM entry WHERE headword = ? ORDER BY id LIMIT 1", (cd["headword"],)).fetchone()
        pos = (row or ("",))[0] or ""
    return pos


def _pos_check(r, kind, c, engine):
    """The candidates a route's rule allows by their part of speech (lookup.pos_allowed); all where it names none."""
    if not (r.rule or {}).get("pos"):
        return lambda cds: cds
    return lambda cds: [cd for cd in cds if lookup.pos_allowed(r.rule, _pos_of(kind, c, cd, engine))]


def _meant(ok, engine, form):
    """M49: a peel beyond the safe rules where another dictionary holds the form as a word lands only on a base whose
    bilingual senses share a word with the form's (M28's property: متشکرم "thanks", متشکر "thankful"); none where
    the language has no bilingual dictionary."""
    return lambda cds: [cd for cd in ok(cds) if engine is not None and _same_meaning(engine, form, cd["headword"])]


def _peeled(code, key, kind, x, c, r, got):
    label = _label(r)
    return _derived(code, key, kind, x, c, _pointed(code, key, kind, x, c, [
        dict(cd, depth=PEEL, how=cd["how"] + [_step("peel", r.how)], **({"label": label} if label else {}))
        for cd in got]))


def _marks_only(a, b):
    """Are two spellings the same letters once their marks (combining signs: a nukta, a vowel sign, a dot) are
    set aside?"""
    # composed (NFC): a letter that carries its mark as one character (Arabic ئ) stays a letter; a sign the script
    # writes apart (the nukta, a vowel sign, a haraka) is set aside
    base = lambda t: "".join(ch for ch in unicodedata.normalize("NFC", t) if unicodedata.category(ch) != "Mn")
    return a != b and base(a) == base(b)


_RESOLVE = {}


def rules(code):
    """The language's rules for this module, lib/lang/<code>.lookup.json's "resolve" ({} where it says none):
    "lone_pronoun_keeps_adjective"  M50: a word typed alone that the analyzer reads as a pronoun keeps the same
                            word's adjective (determiner) entry beside the pronoun's (shown_order, analyzer_chooses);
    "peel_per_dictionary"   M49: where another dictionary holds the form as a word, this one is still peeled beyond
                            the safe rules, onto a base whose bilingual senses share a word with the form's (find);
    "bilingual_word_stops"  the bilingual dictionary holding the form as a word of its own: no analyzer lemma answers
                            for it in an own source (find);
    "form_before_spelling"  where an own source holds the form only through a spelling that changes it (Persian
                            اون: آون), the word the bilingual dictionary says the form AS WRITTEN is a form of comes
                            first (find, M10; never Arabic, whose unvowelled spelling is the word as written);
    "letter_name"           a regular expression: an entry whose first sense matches is a letter's name, shown after
                            every word's at the door (shown_order: Spanish ve after ir and ver);
    "form_note_refused"     a regular expression: a bilingual form row whose note matches is no word written alone
                            and is not followed (_forms);
    "analyzer_longest_stem" {"strip": the infinitive's ending}: the analyzer's lemma whose stem covers most of the
                            form's beginning first (_lemmas);
    "analyzer_chooses"      the analyzer's reading chooses among the homographs a step reached (_analyzer_choice),
                            and a word that never inflects is no analyzer lemma of another form (find);
    "analyzer_name_is_itself"  a name is its own lemma: the analyzer's lemma read as a name, or an entry that is a
                            name, answers only for the form itself (find);
    "peel_capital_needs_apostrophe"  a word typed with a capital and no apostrophe is never peeled, where no sentence
                            is given (find: Turkish writes a name's ending after an apostrophe, Kabila is no kabil);
    "peel_as_written"       [peel rule classes]: the word one of them leaves answers only as written, never through
                            its form rows (find: Turkish Sisi'ye, never sis by sisi);
    "analyzer_itself_after" [peel rule classes]: after one of them, the analyzer's reading of the word left AS ITSELF
                            chooses too (_analyzer_choice: l'équipe, équipe the noun, never équiper);
    "compound_tail_is_no_form"  a bilingual form row naming the form's own last part, where the dictionary holds the
                            form and its first part as words, is not followed (_forms);
    "analyzer_chooses_form_rows"  where the form rows lead to several words, the analyzer's lemma keeps the one it
                            names (find);
    "commoner_first"        false: a page leaves several lemmas' order as the dictionary gives it (commoner_first);
    "analyzer_lemma"        [{"pattern", "head", "stems_in_form"}]: the analyzer's lemma as the dictionaries head
                            the word, before any step looks for it (as_written_lemmas)."""
    base = code.split("-")[0]
    if base not in _RESOLVE:
        p = os.path.join(HERE, "lang", "%s.lookup.json" % base)
        d = langfile.read(p).get("resolve")
        _RESOLVE[base] = d if isinstance(d, dict) else {}
    return _RESOLVE[base]


def as_written_lemmas(code, lemmas, form=None):
    """The analyzer's lemmas as the language's dictionaries head their words (rules' "analyzer_lemma": a list of
    {"pattern", "head", "stems_in_form"}).  UDPipe writes a Persian verb's lemma as its two stems joined by # (کرد#کن);
    the dictionaries head it by the infinitive, the past stem with -ن (کردن).  With "stems_in_form", a lemma none of
    whose stems (the pattern's groups) the form holds, through the language's fold, is the analyzer's misreading out
    of its sentence (شوند read as کرد#کن) and is dropped.  A lemma no rule matches stays as it is."""
    rw = [(re.compile(r["pattern"]), r["head"], r.get("stems_in_form")) for r in rules(code).get("analyzer_lemma") or ()]
    f = _fold(code, form) if form else ""
    out = []
    for l in lemmas:
        for rx, head, stems in rw:
            m = rx.search(l or "")
            if not m:
                continue
            h = m.expand(head)
            if stems and form is not None and not _stems_in_form(code, m.groups(), h, f, stems):
                l = None
            else:
                l = h
            break
        if l:
            out.append(l)
    return list(dict.fromkeys(out))


def _stems_in_form(code, groups, head, folded, stems):
    """Does the form hold the lemma's stems, as the dictionary knows them?  The first group (the stem the head is
    built from: کرد of کردن) written in the form; or another group (the present stem: کن) written in the form AND
    named by the bilingual dictionary's form rows as that head's (a row whose note matches stems["note"]: "present
    stem").  UDPipe's نوشید#نكش for نکشید, داشت#بذار for بذارید: neither the first stem in the form nor a present
    stem of that head -- a misreading."""
    first, rest = groups[0], groups[1:]
    if first and _fold(code, first) in folded:
        return True
    note = (stems or {}).get("note") if isinstance(stems, dict) else None
    engine = next((c for _k, kind, _x, c in _sources(code, None) if kind == "engine"), None)
    if not note or engine is None:
        return False
    for g in rest:
        if g and _fold(code, g) in folded and any(h == head and re.search(note, n or "")
                                                  for _e, h, n in _engine_form_heads(engine, g)):
            return True
    return False


_WRITTEN_SO = {}


def written_so(code):
    """Does the language's own dictionary title a word bare, so that a title carrying marks is ANOTHER word?
    lib/lang/<code>.ownwiki.json's "bare_title_is_its_word" (the Persian Wiktionary: دل, heart, beside دُل, bucket).
    An edition that titles its words with their marks (the Arabic Wiktionary) says nothing, and nothing changes."""
    base = code.split("-")[0]
    if base not in _WRITTEN_SO:
        p = os.path.join(HERE, "lang", "%s.ownwiki.json" % base)
        _WRITTEN_SO[base] = langfile.read(p).get("bare_title_is_its_word") is True
    return _WRITTEN_SO[base]


def _written_so(code, kind, word, cands):
    """The candidates a step's bare word (the peel's stem, a bilingual form row's head) meets in an own source whose
    titles are bare (written_so): where one is written EXACTLY as the word, those that differ from it only by marks
    the word does not carry (Persian دُل beside دل) are other words and give way; where none is, all stay.  Another
    spelling (a letters variant, another case) stays."""
    if kind != "own" or not written_so(code):
        return cands
    n = lambda t: unicodedata.normalize("NFC", t or "")
    if not any(n(cd["headword"]) == n(word) for cd in cands):
        return cands
    return [cd for cd in cands if not _marks_only(n(cd["headword"]), n(word))]


def _cand(src, eid, head, how, depth):
    return {"source": src, "id": eid, "headword": head, "how": how, "depth": depth}


def _step(step, detail=""):
    return {"step": step, "detail": detail}


def _written(code, key, kind, x, c, form, how0):
    """Depth 0 in one source: [Candidate] for `form` itself (its fold), its redirect."""
    out = []
    if kind == "engine":
        for eid, h in _engine_heads(c, form):
            out.append(_cand(key, eid, h, how0 + [_step("as-written")], AS_WRITTEN))
        if not out:
            for r in lookup._routes(form, languages.get_or_default(code)):
                if r.kind != "surface" or r.form == form:
                    continue
                for eid, h in _engine_heads(c, r.form):
                    out.append(_cand(key, eid, h, how0 + [_step("spelling", r.how)], AS_WRITTEN))
                if out:
                    break
        return out
    if kind == "bilingual-own":
        for e in owndict._bi_entries(c, code, x, form, False):
            out.append(_cand(key, e["id"], e["headword"],
                             how0 + [_step("as-written" if e["headword"] == form else "spelling")], AS_WRITTEN))
        return out
    f = _fold(code, form)
    if not f:
        return out
    for eid, w in owndict.lowercase_first(form, _own_rows(c, f), lambda r: r[1]):
        out.append(_cand(key, owndict._id(code, x, eid), w,
                         how0 + [_step("as-written" if w == form else "spelling")], AS_WRITTEN))
    if not out:
        targets = list(dict.fromkeys(t for (t,) in c.execute("SELECT target FROM redirect WHERE folded = ?", (f,))))
        # a page that sends to SEVERAL (zh.wiktionary's soft redirects: 还 -> 還, 不, 否 ...) is no redirect but a
        # list of guesses: each labelled, at the peel's depth, never certain (694 such pages in zh, 107 in hi)
        label = "one of several: %s" % ", ".join(targets) if len(targets) > 1 else ""
        for t in targets:
            for eid, w in _own_rows(c, _fold(code, t)):
                cd = _cand(key, owndict._id(code, x, eid), w, how0 + [_step("redirect", t + (", " + label if label else ""))],
                           PEEL if label else AS_WRITTEN)
                if label:
                    cd["label"] = label
                out.append(cd)
    return out


def _own_form_rows(code, key, x, c, form, how0, seen):
    """An own source's form rows of `form`, followed to the entries they lead to (a form of a form included)."""
    out = []
    for lemma, tags in c.execute("SELECT lemma, tags FROM form WHERE folded = ?", (_fold(code, form),)).fetchall():
        for head in owndict._form_heads(c, lemma):
            for (eid,) in c.execute("SELECT id FROM entry WHERE word = ? ORDER BY id", (head,)):
                i = owndict._id(code, x, eid)
                if i not in seen:
                    seen.add(i)
                    tl = json.loads(tags or "[]")
                    t = ", ".join(tl)
                    cd = _cand(key, i, head, how0 + [_step("form-row", "form of %s%s" % (
                        head, " (%s)" % t if t else ""))], FORM)
                    cd["tags"] = tl         # the door's "a form of X (ablative)", as the established lookup gives it
                    out.append(cd)
    return out


def _forms(code, key, kind, x, c, form, engine, how0):
    """Depth 2 in one source: its own form rows, then the engine dictionary's form row of `form`, whose headword is
    looked for here as written and, where this source holds it only as a form (Arabic لدى), through its form rows."""
    out, seen = [], set()
    if kind == "own":
        out = _own_form_rows(code, key, x, c, form, how0, seen)
    elif kind == "engine":
        for eid, h, note in _engine_form_heads(c, form):
            cd = _cand(key, eid, h, how0 + [_step("form-row", "form of %s%s" % (
                h, " (%s)" % note if note else ""))], FORM)
            cd["tags"] = [note] if note else []
            out.append(cd)
    if out or engine is None or kind == "engine":
        return out
    refused = rules(code).get("form_note_refused")
    for eid, h, note in _engine_form_heads(engine, form):
        if refused and re.search(refused, note or ""):
            continue            # no word written alone (a present stem): never followed (rules' "form_note_refused")
        if rules(code).get("compound_tail_is_no_form") and h != form and form.lower().endswith(h.lower()) \
                and _engine_heads(engine, form) and (_engine_heads(engine, form[:len(form) - len(h)])
                                                     or _written(code, key, kind, x, c, form[:len(form) - len(h)], [])):
            continue            # hier+von: the compound's last part, not the word it is a form of
        # the engine says which word the form is, part of speech and all: the own entry reached from its head (an
        # unvowelled fold, a form row) must be that word -- never a verb for its noun (Arabic النمر is a form of the
        # noun نمر; نَمُرُّ "we pass", of أَمَرَّ, folds the same; the read of 12-25)
        hp = (engine.execute("SELECT pos FROM entry WHERE id = ?", (eid,)).fetchone() or ("",))[0] or ""
        got = _written(code, key, kind, x, c, h, how0)
        if not got and kind == "own":
            got = _own_form_rows(code, key, x, c, h, how0, set())
        spelt = ""
        if not got:
            # the head as this source spells it (Hindi मंज़िल, here मंजिल): a letters variant of the same letters, its
            # marks aside -- never another letter (Arabic سيد is not سئد) or another character (Chinese)
            for v, why in _variants(code, h):
                if not _marks_only(h, v):
                    continue
                got = _written(code, key, kind, x, c, v, how0)
                if got:
                    spelt = "; spelled %s here: %s" % (v, why)
                    break
        # of the entries of the head's part of speech, the one written exactly as the head (_written_so)
        if hp:
            got = [cnd for cnd in got if _pos_of(kind, c, cnd, None) in ("", hp)]
        got = _written_so(code, kind, h, got)
        for cnd in got:
            if cnd["id"] not in seen:
                seen.add(cnd["id"])
                cnd["how"] = how0 + [_step("bilingual-form", "form of %s%s%s" % (
                    h, " (%s)" % note if note else "", spelt))]
                cnd["depth"] = FORM
                out.append(cnd)
    return out


_LEMMAS = {}
_UPOS = {}                      # (code, form, lemma) -> the analyzer's part of speech of that lemma, where it says one
_LEMMAS_GEN = [None]


_SENT = threading.local()        # the word's reading IN ITS SENTENCE, where the caller has one (in_sentence)


@contextlib.contextmanager
def in_sentence(code, form, token):
    """THE WORD READ IN ITS SENTENCE: within this block the lookup of `form` takes the analyzer's reading of it from
    `token` -- the analyzer's Token over the word in the analysis of its sentence, as the glossing already holds it
    (glossunits' w["_token"]) -- in place of the analyzer's reading of the bare form.  Each syntactic word the token
    holds answers for its own piece too (l'idée: idée as the sentence reads it).  No token: nothing changes, and the
    bare word is read as before (the Dictionary door's box)."""
    if token is None:
        yield
        return
    import dataclasses
    t = token if isinstance(token, dict) else dataclasses.asdict(token)
    got = {(code, form): [t]}
    for w in t.get("words") or ():
        piece = w.get("surface")
        if piece and piece != form and w.get("lemma"):
            got.setdefault((code, piece), [{"selection": {"lemma": w["lemma"]}, "words": [w]}])
    old, old_upos = getattr(_SENT, "map", None), getattr(_SENT, "upos", None)
    _SENT.map = dict(old or {})
    _SENT.map.update(got)
    _SENT.upos = {}                 # this sentence's readings only: never a word's reading in another sentence
    try:
        yield
    finally:
        _SENT.map, _SENT.upos = old, old_upos


def _sentence_tokens(code, form):
    m = getattr(_SENT, "map", None)
    return m.get((code, form)) if m else None


@contextlib.contextmanager
def alone():
    """A WORD TYPED ALONE (the Dictionary door's box, owndict.entries(quoted=True) with no token): within this block
    a step that chooses among the entries a form reached by the analyzer's reading of the BARE word -- a guess, with
    no sentence -- ORDERS them, its reading first, and removes none (M6, the read of seed 1232: suis kept only etre
    and lost suivre).  Inside in_sentence the reading chooses, as it always has; a caller that composes never sets
    this."""
    old = getattr(_SENT, "alone", False)
    _SENT.alone = True
    try:
        yield
    finally:
        _SENT.alone = old


def _chosen(chosen, cands):
    """`chosen`, the candidates a reading picked out of `cands`: alone, every one of `cands`, the chosen first."""
    if not getattr(_SENT, "alone", False):
        return chosen
    ids = {id(cd) for cd in chosen}
    return list(chosen) + [cd for cd in cands if id(cd) not in ids]


def _upos(code, form, lemma):
    """The analyzer's part of speech of `lemma` for `form`: its reading in the sentence where one is given
    (in_sentence), else the bare form's."""
    m = getattr(_SENT, "upos", None)
    if m is not None and (code, form) in m:
        return m[(code, form)].get(lemma)
    return _UPOS.get((code, form, lemma))


def _has_upos(code, form, lemma):
    m = getattr(_SENT, "upos", None)
    if m is not None and (code, form) in m:
        return lemma in m[(code, form)]
    return (code, form, lemma) in _UPOS


def _read_tokens(code, form, toks, upos):
    """The lemmas the analyzer's tokens give `form`, and each one's part of speech into `upos` ({lemma: upos})."""
    got = []
    # ONE token or nothing: a form the analyzer cuts into several is several words, and no piece's
    # lemma is its own (Japanese 前妻殺し -> 前, Chinese 不可能 -> 不; the read of 12-25)
    for t in toks if len(toks) == 1 else ():
        # the analyzer's own choice first, then its syntactic words, then the other readings: Arabic
        # عمره lists the verb عَمَرَ first and selects عُمْر, age (the read of 12-25: 7 of 8)
        got += [(t.get("selection") or {}).get("lemma")]
        got += [w.get("lemma") for w in t.get("words") or ()]
        got += [c.get("lemma") for c in t.get("candidates") or ()]
        # a token of several syntactic words with a content word among them: the function words beside
        # it are its clitics, never the form's lemma (Italian insegnarvi is insegnare, never vi)
        ws = [w for w in t.get("words") or () if w.get("lemma")]
        content = {w["lemma"] for w in ws if (w.get("upos") or "").lower() in _CONTENT}
        # a piece whose lemma the analyzer does not give stands beside the clitic as its host (Persian همه‌اش,
        # سوزانش: the host's lemma not given, the clitic ـش's او is still no lemma of the form; the read of seed 1231)
        host = len(t.get("words") or ()) > 1 and any(not w.get("lemma") for w in t.get("words") or ())
        if (len(ws) > 1 and content) or host:
            clitic = {w["lemma"] for w in ws if (w.get("upos") or "").lower() in _FUNCTION} - content
            got = [l for l in got if l not in clitic]
        # each lemma's part of speech, as the analyzer says it: its syntactic word's, else a reading's
        for w in list(t.get("words") or ()) + list(t.get("candidates") or ()):
            if w.get("lemma") and w.get("upos"):
                upos.setdefault(w["lemma"], w["upos"].lower())
    return got


def _lemmas_from(code, form, got, upos):
    """`got` as the dictionaries head the words, ordered (rules' analyzer_lemma, analyzer_longest_stem)."""
    got = [l for l in dict.fromkeys(got) if l]
    # each lemma as the dictionaries head it (rules' "analyzer_lemma"), keeping its part of speech
    for l in got:
        for w in as_written_lemmas(code, [l], form):
            if w != l and l in upos:
                upos.setdefault(w, upos[l])
    got = [l for l in as_written_lemmas(code, got, form) if l != form]
    longest = rules(code).get("analyzer_longest_stem")
    if longest:
        # a language that builds words by endings: the lemma whose stem covers most of the form's beginning first
        # (Turkish karşılaştığımı: karşılaşmak before karşı); one whose stem does not begin it keeps its place after
        strip = re.compile(longest.get("strip") or "$^")
        low = form.casefold()

        # only among the readings of the analyzer's own choice's part of speech: a pronoun's case (bunun, of bu)
        # is never a verb whose stem is longer (bunmak), nor onun a number (on)
        first = upos.get(got[0]) if got else None

        def cover(l):
            stem = strip.sub("", l).casefold()
            same = first and upos.get(l) == first
            return -len(stem) if same and stem and low.startswith(stem) else 1
        got = sorted(got, key=cover)
    return got


def _lemmas(code, form):
    """The installed analyzer's lemmas of `form` (other than itself), [] where none is installed: its reading in
    the word's sentence where the caller gives one (in_sentence), else its reading of the bare form."""
    sent = _sentence_tokens(code, form)
    if sent is not None:
        m = _SENT.upos
        if (code, form, "_got") not in m:
            up = {}
            got = _lemmas_from(code, form, _read_tokens(code, form, sent, up), up)
            m[(code, form)] = up
            m[(code, form, "_got")] = got
        return m[(code, form, "_got")]
    k = (code, form)
    try:
        import analyzer
        gen = analyzer._generation          # bumped by analyzer.clear_cache(), as an install from Settings ends
    except Exception:           # noqa: BLE001
        gen = None
    if _LEMMAS_GEN[0] != gen:
        _LEMMAS.clear()
        _UPOS.clear()
        _LEMMAS_GEN[0] = gen
    if k not in _LEMMAS:
        got, up = [], {}
        try:
            import analyzer
            if analyzer.available(code):
                r = analyzer.to_plain(analyzer.analyze(code, form))
                got = _read_tokens(code, form, [t for t in r.get("tokens") or () if t], up)
        except Exception:       # noqa: BLE001  an analyzer that fails says nothing
            got, up = [], {}
        for l, u in up.items():
            _UPOS.setdefault((code, form, l), u)
        got = _lemmas_from(code, form, got, up)
        for l, u in up.items():
            _UPOS.setdefault((code, form, l), u)
        _LEMMAS[k] = got
        if len(_LEMMAS) > 20000:
            _LEMMAS.clear()
            _UPOS.clear()
    return _LEMMAS[k]


# THE VERB OR NOT, in the universal parts of speech the analyzers and the own dictionaries both write: a lemma read as
# a verb lands only on a verb's entry, a lemma read as anything else never on a verb's, where both say which.  Any
# other part of speech ("phrase", "abbrev", "") says nothing.
_VERBAL = {"verb": True, "aux": True}
_VERBAL.update({p: False for p in ("noun", "propn", "name", "adj", "num", "pron", "det", "adp", "prep", "cconj",
                                   "sconj", "conj", "part", "adv", "intj")})


# the content words and the function words, in the universal parts of speech
_CONTENT = {"verb", "noun", "adj", "adv", "propn", "num"}
_FUNCTION = {"pron", "det", "adp", "cconj", "sconj", "part", "aux"}


_CLOSED_POS = {"adp", "prep", "postp", "cconj", "sconj", "conj", "pron", "det", "part", "particle", "aux"}


def _voice_ending(code, lemma):
    """The language's voice endings (rules' verb_voice) the lemma ends in, a letter or more left before them."""
    vv = rules(code).get("verb_voice") or {}
    return [v for v in vv.get("voice") or () if lemma.endswith(v) and len(lemma) > len(v) + 1]


def _voiced(code, key, kind, x, c, lemma):
    """M26: a verb lemma of the analyzer that meets no verb entry (Turkish alın, the passive stem of alınmıştır, meets
    the forehead) and ends in one of the language's voice endings (rules' verb_voice: "voice", the passive, causative,
    reciprocal and reflexive endings; "infinitive", the dictionary form's endings): the derived verb with its
    infinitive (alınmak) where an entry has it, then the base less the ending (almak).  [] where none: the lemma's
    own entries stay."""
    vv = rules(code).get("verb_voice")
    if not vv:
        return []
    infs = vv.get("infinitive") or ()
    ends = _voice_ending(code, lemma)
    if not ends:
        return []
    out, seen = [], set()
    for stem in [lemma] + [lemma[:-len(v)] for v in sorted(ends, key=len)]:
        for inf in infs:
            for cd in _written(code, key, kind, x, c, stem + inf, []):
                if cd["id"] not in seen and _VERBAL.get(_pos_of(kind, c, cd, None)) and \
                        _fold(code, cd["headword"]) == _fold(code, stem + inf):
                    seen.add(cd["id"])
                    out.append(dict(cd, depth=ANALYZER, how=[_step("analyzer", "lemma %s, the verb %s" % (
                        lemma, stem + inf))] + cd["how"][1:]))
    return out


_COMMON_EN = {"used", "with", "that", "this", "from", "which", "word", "form", "given", "name", "male", "female",
              "person", "thing", "something", "someone", "having", "being", "made", "make", "also", "other", "into",
              "without", "about", "more", "most", "like", "kind", "sort", "part", "state", "quality", "relating",
              "the", "and", "for", "one", "any", "who", "its", "his", "her", "not", "but", "are", "was", "has", "had",
              "all", "can", "out", "way", "use", "act", "get", "put", "set", "see", "him", "she", "you", "our", "may",
              "too", "two", "own", "new", "old", "per", "via", "etc", "bit", "lot"}


def _meaning_stems(engine, head):
    try:
        rows = engine.execute("SELECT sense FROM entry WHERE headword = ?", (head,)).fetchall()
    except sqlite3.Error:
        return set()
    words = re.findall(r"[a-z]{3,}", " ".join((r[0] or "") for r in rows).lower())
    return {w[:4] for w in words if w not in _COMMON_EN}


def _same_meaning(engine, form, lemma):
    """M28: do the bilingual dictionary's senses of the form and of the lemma share a word (its first four letters,
    a word of three or more, the commonest of the senses' own words aside: کلیدی and کلید share key)?  چیزی "something" and چیز "thing,
    something" share none by that (both common), so "something" counts only where it is all the form says."""
    a, b = _meaning_stems(engine, form), _meaning_stems(engine, lemma)
    if not a:
        try:
            rows = engine.execute("SELECT sense FROM entry WHERE headword = ?", (form,)).fetchall()
        except sqlite3.Error:
            rows = []
        alone = {re.sub(r"[^a-z ]", "", (r[0] or "").lower()).strip() for r in rows}
        try:
            lrows = engine.execute("SELECT sense FROM entry WHERE headword = ?", (lemma,)).fetchall()
        except sqlite3.Error:
            lrows = []
        lw = set(re.findall(r"[a-z]{3,}", " ".join((r[0] or "") for r in lrows).lower()))
        return bool(alone and all(t and set(t.split()) <= lw for t in alone))
    return bool(a & b)


def _spoken_look_up(code, form):
    """The hits of the bilingual dictionary's look-up of the typed word (its first word), where the spoken pass
    (lib/spoken.py) runs: [] where that dictionary is not installed."""
    try:
        if not lookup.available(code):
            return []
        r = lookup.look_up(code, form)
    except Exception:           # noqa: BLE001  a look-up that breaks answers nothing here
        return []
    words = (r or {}).get("words") or ()
    return list(words[0].get("hits") or ()) if words else []


def _spoken(code, key, form, analyze):
    """M30, an own source's last step where nothing else answered (rules' spoken_step): the spoken pass's reading of
    the form, its formal word, the words a join is written for (اینکه: این, که), or the host its clitics were taken
    off (چطوره: چطور), each looked for in this source by the steps above.  A reading of the pass's table or of the
    dictionary's own colloquial page ("table", "entry") is taken; one of its rules only where every hit of the
    look-up is of the spoken pass (گرچه: اگرچه beside it); never one the rules' "refuse" names a guess."""
    hits = _spoken_look_up(code, form)
    sp = next((h["spoken"] for h in hits if h.get("spoken")), None)
    if not sp or not sp.get("as"):
        return []
    conf = rules(code)["spoken_step"]
    if conf.get("refuse") and re.search(conf["refuse"], sp.get("why") or ""):
        return []
    if sp.get("kind") not in ("table", "entry") and not all(h.get("spoken") for h in hits):
        return []
    parts = sp.get("parts") or sp["as"].split()
    words = parts[:1] if sp.get("pieces") else parts
    exact, other, seen = [], [], set()
    _SENT.spoken = True
    try:
        for w in words:
            if len(w) < 2:
                continue            # a single letter is a piece, never a word looked for alone (فراونی: no ی)
            for cd in find(code, w, sources=[key], analyze=analyze):
                if cd["id"] not in seen:
                    seen.add(cd["id"])
                    # each word's entries written exactly as it first, of every word in turn (اینکه: این, که,
                    # then آین; به, the preposition, before بَه, bah): an order only
                    (exact if cd["headword"] == w else other).append(
                        dict(cd, depth=PEEL, how=[_step("spoken", sp.get("why") or "")] + cd["how"]))
    finally:
        _SENT.spoken = False
    return exact + other


def _reduced(code, key, kind, x, c, lemma):
    """M33: an analyzer lemma that meets NO entry (candelina, rosat), reduced by the language's derivational endings
    (rules' lemma_reduce: [ending, replacement, [part of speech, ...]], a closed class, tried in order) to the first
    word that has an entry of a part of speech the rule names (candela, rosar), written so."""
    for end, rep, pos in rules(code)["lemma_reduce"]:
        if not lemma.endswith(end) or len(lemma) < len(end) + 3:
            continue
        w = lemma[:len(lemma) - len(end)] + rep
        got = [dict(cd, depth=ANALYZER, how=[_step("analyzer", "lemma %s, the word %s" % (lemma, w))] + cd["how"][1:])
               for cd in _written(code, key, kind, x, c, w, [])
               if _fold(code, cd["headword"]) == _fold(code, w) and (_pos_of(kind, c, cd, None) or "") in pos]
        if got:
            return got
    return []


_ACUTE = str.maketrans("áéíóú", "aeiou")


def _enclitic(code, key, kind, x, c, form):
    """M38: one or two enclitic pronouns off the end of the form (rules' enclitics: "pronouns", "max", "joiner",
    "unaccent"), fewest first; the stem as written, then (unaccent) with its acute accents set aside (decír: decir),
    answers where it reaches a verb, as written or by its own form rows (dé: dar)."""
    conf = rules(code)["enclitics"]
    prons = sorted(conf.get("pronouns") or (), key=len, reverse=True)
    j = conf.get("joiner") or ""
    frontier, stems = [(form, [])], []
    for _ in range(conf.get("max") or 2):
        nxt = []
        for f, off in frontier:
            for p in prons:
                tail = j + p
                if f.lower().endswith(tail) and len(f) - len(tail) >= 2:
                    nxt.append((f[:len(f) - len(tail)], [p] + off))
        stems += nxt
        frontier = nxt
    for s, off in stems:
        for t in dict.fromkeys([s] + ([s.translate(_ACUTE)] if conf.get("unaccent") else [])):
            seen, got = set(), []
            for cd in _written(code, key, kind, x, c, t, []) + _own_form_rows(code, key, x, c, t, [], set()):
                if cd["id"] not in seen and _VERBAL.get(_pos_of(kind, c, cd, None) or ""):
                    seen.add(cd["id"])
                    got.append(dict(cd, depth=PEEL, how=[_step("peel", "the enclitic %s taken off" % "-".join(off))]
                                    + cd["how"]))
            if got:
                return got
    return []


def _compound(code, key, kind, x, c, form, engine):
    """M31, the last step of an own source that nothing else answered: the bilingual dictionary's own statement that
    the form is a compound of a form of a word (rules' bilingual_compound; Italian mettila: "compound of metti, the
    ... imperative form of mettere, with la"): the own entry of that word, of the part of speech the bilingual gives
    the compound.  Last, so that a peel the own source answers comes first (divertiti: divertirsi, not divertire)."""
    try:
        rows = engine.execute("SELECT pos, sense FROM entry WHERE headword = ?", (form,)).fetchall()
    except sqlite3.Error:
        return []
    out, seen = [], set()
    for hp, sense in rows:
        m = re.match(rules(code)["bilingual_compound"], sense or "")
        if not m:
            continue
        for cnd in _written_so(code, kind, m.group(1), [
                cd for cd in _written(code, key, kind, x, c, m.group(1), [])
                if _pos_of(kind, c, cd, None) in ("", hp or "")]):
            if cnd["id"] not in seen:
                seen.add(cnd["id"])
                out.append(dict(cnd, depth=PEEL, how=[_step("bilingual-form", "%s: %s" % (
                    form, (sense or "").split("\n")[0]))] + cnd["how"][1:]))
    return out


def _derived_verb(code, key, kind, x, c, form, lemma, got):
    """M26, the converse: `got` (the base's entries, a verb among them) with, before them, the entries of the derived
    verb whose stem (the base's stem and a voice ending, rules' verb_voice "voice" and "derive") begins the form and
    that the dictionary has as a verb: tanıtmakla, the analyzer's tanımak -> tanıtmak first."""
    vv = rules(code).get("verb_voice")
    if not vv or not any(_VERBAL.get(_pos_of(kind, c, cd, None)) for cd in got):
        return got
    low = form.casefold()
    for inf in vv.get("infinitive") or ():
        if not lemma.casefold().endswith(inf):
            continue
        stem = lemma[:-len(inf)]
        for v in sorted(set((vv.get("voice") or []) + (vv.get("derive") or [])), key=len, reverse=True):
            d = stem + v
            if not low.startswith(d.casefold()):
                continue
            lead = [dict(cd, depth=ANALYZER, how=[_step("analyzer", "lemma %s, the verb %s" % (lemma, d + inf))]
                         + cd["how"][1:])
                    for cd in _written(code, key, kind, x, c, d + inf, [])
                    if _VERBAL.get(_pos_of(kind, c, cd, None)) and _fold(code, cd["headword"]) == _fold(code, d + inf)]
            if lead:
                ids = {cd["id"] for cd in lead}
                return lead + [cd for cd in got if cd["id"] not in ids]
    return got


def _as_analyzed(kind, c, lemma, upos, cands):
    """The candidates the analyzer's lemma meets, as the analyzer wrote it.  An entry written EXACTLY as the lemma
    (its marks, its case: Arabic بَاب, Turkish olmak) is the analyzer's word, and where there is one only it answers;
    the part of speech is the TOKEN's (a Turkish participle is a NOUN of the lemma olmak), so it never refuses that
    entry.  Where the lemma is met only through the fold (another vowelling, another case), an entry whose part of
    speech contradicts the analyzer's (the verb or not, _VERBAL) is another word: الحرب read as the noun حَرْب never
    lands on the verb حَرَبَ.  Then, among what is left, the entries of the analyzer's own part of speech alone where
    there are any."""
    n = lambda t: unicodedata.normalize("NFC", t or "")
    exact = [cd for cd in cands if n(cd["headword"]) == n(lemma)]
    v = _VERBAL.get(upos or "")
    if not exact and v is not None:
        cands = [cd for cd in cands if _VERBAL.get(_pos_of(kind, c, cd, None)) in (None, v)]
    cands = exact or cands
    # among homographs, those of the analyzer's own part of speech first and alone (datemi: the verb dare, not the
    # noun; glielo: the pronoun gli, not the article); where none is, all stay
    same = [cd for cd in cands if upos and _pos_of(kind, c, cd, None) == _POS_AS_ENGINE.get(upos, upos)]
    return same or cands


def _class(pos):
    """A part of speech's class, in the engine dictionaries' words: "verb", "function" or "content"; "" for none."""
    if pos in ("verb", "aux"):
        return "verb"
    if pos in ("pron", "det", "prep", "adp", "conj", "cconj", "sconj", "part"):
        return "function"
    if pos in ("noun", "adj", "adv", "num", "name", "propn"):
        return "content"
    return ""


# the dictionaries' parts of speech of words that never inflect: one is reached through the analyzer's lemma only
# where the lemma is the form itself (German Lane, read alone as an adjective Lan, never LAN, a network)
_UNINFLECTED = {"abbrev", "sym", "symbol", "intj", "interj", "letter", "character"}


def _analyzer_choice(code, lc, kind, c, word, cands, analyze=True, itself=False):
    """THE ANALYZER'S READING CHOOSES AMONG HOMOGRAPHS a step reached for `word` (a form row's head, the word left
    after an elision or a clitic, a variant's entry and its form rows), where the language's data says so (rules'
    "analyzer_chooses"):
    - the entries of a lemma the analyzer names, of the part of speech it gives that lemma, alone where there are any
      (Italian hai: avere the verb, never the noun; French achète, after j': acheter, never the insect);
    - else, an entry of a lemma it names that is a noun, where the analyzer reads that lemma as a determiner
      (Spanish mis read as the determiner mi, the entry the note mi), gives way;
    - else nothing changes."""
    if not analyze or kind != "own" or not cands or not rules(code).get("analyzer_chooses"):
        return cands
    lemmas = _lemmas(lc, word)
    # the analyzer's reading of the word AS ITSELF chooses too: French équipe, left by l'équipe, read as the noun
    # équipe keeps that entry, and équiper, whose form it also is, gives way (the reads of seed 1229)
    # (`itself`: after a peel rule of a class the language names, rules' "analyzer_itself_after"; never after a
    # pronoun after a hyphen, which marks a verb the word read alone takes for a noun: téléphone-moi)
    if itself and _has_upos(lc, word, word):
        lemmas = lemmas + [word]
    if not lemmas:
        return cands
    n = lambda t: unicodedata.normalize("NFC", t or "")
    up = {}
    for l in lemmas:
        u = _upos(lc, word, l)
        if u:
            up.setdefault(n(l), _POS_AS_ENGINE.get(u, u))
    if not up:
        return cands
    pos = {id(cd): _pos_of(kind, c, cd, None) for cd in cands}
    # M50: alone, a reading as a pronoun keeps the same word's adjective (the determiner) beside it (shown_order),
    # where the word has a pronoun's entry of its own (never French prunes, read alone as a pronoun)
    lone = {n(cd["headword"]) for cd in cands if pos[id(cd)] == "pron"} \
        if getattr(_SENT, "alone", False) and rules(code).get("lone_pronoun_keeps_adjective") else ()
    fits = lambda cd: n(cd["headword"]) in up and (pos[id(cd)] == up[n(cd["headword"])] or
                                                   {pos[id(cd)], up[n(cd["headword"])]} <= {"verb", "aux"} or
                                                   n(cd["headword"]) in lone and up[n(cd["headword"])] == "pron" and
                                                   pos[id(cd)] in ("adj", "det"))
    pick = [cd for cd in cands if fits(cd)]
    if pick:
        return _chosen(pick, cands)
    # the other class, narrowly: a DETERMINER against a NOUN.  Wiktionaries head a determiner as an adjective, an
    # analyzer reads a participle as a noun or an adjective, and UDPipe reading one word out of its sentence takes a
    # plural for a pronoun (Italian dorsi, dorso PRON): those say nothing
    clash = lambda cd: n(cd["headword"]) in up and pos[id(cd)] == "noun" and up[n(cd["headword"])] == "det"
    return _chosen([cd for cd in cands if not clash(cd)], cands)


def _pointed(code, key, kind, x, c, cands):
    """The entries the found ones point at (own sources with a recipe's pointers), each after the one pointing."""
    rules = pointers(code) if kind == "own" else []
    if not rules:
        return cands
    out, seen = [], {cd["id"] for cd in cands}
    # where the titles are bare (written_so) and one is titled as the form is, a title met only through the fold is
    # another word, and its pointers are not followed (اگر, if: never آگر's pointer to آگور, brick)
    exact = written_so(code) and any((cd["how"] or [{}])[0].get("step") == "as-written" for cd in cands)
    for cd in cands:
        out.append(cd)
        if exact and (cd["how"] or [{}])[0].get("step") == "spelling":
            continue
        eid = int(str(cd["id"]).rpartition(":")[2])
        glosses = [g.strip() for (g,) in c.execute("SELECT gloss FROM sense WHERE entry_id = ? ORDER BY n", (eid,))]
        # a rule marked `whole` is followed only from an entry that is nothing but pointers (Chinese 声: 「聲」的異體字),
        # never from one sense among others (來's 同「徠」, an old use)
        only = all(any(rx.match(g) for rx, _w, _h in rules) for g in glosses)
        for gloss in glosses:
            for rx, why, whole in rules:
                m = rx.match(gloss)
                if not m or (whole and not only):
                    continue
                tos = _written(code, key, kind, x, c, m.group("to"), [])
                if not tos:
                    # M48: the word this source names, where it lacks the word: asked of the other dictionaries of
                    # the language (_shared: Turkish Wiktionary's endişelendiriyor names endişelendirmek, KeNet's)
                    cd["named"] = list(cd.get("named") or ()) + [m.group("to")]
                for to in tos:
                    if to["id"] not in seen:
                        seen.add(to["id"])
                        to["how"] = cd["how"] + [_step("pointer", "%s %s" % (why, m.group("to")))]
                        to["depth"] = cd["depth"]
                        out.append(to)
                break
    return out


def _engine(code, form, variety):
    """The engine dictionary's candidates: lookup.look_up's own answer for the form, as it is (step 2 of the mend: the
    engine's routes are not re-implemented here, so what the engine finds is what it found before, byte for byte),
    each hit a Candidate whose step says how look_up reached it -- the form as written or spelled ("as-written",
    "spelling"), a form row naming another headword ("form-row"), an affix taken off ("peel")."""
    try:
        w = (lookup.look_up(code, form, variety=variety).get("words") or [{}])[0]
    except Exception:           # noqa: BLE001  no dictionary, a refused word: no candidates
        return []
    out = []
    for h in w.get("hits") or ():
        head = h.get("headword") or ""
        if w.get("kind") == "affix":
            depth, how = PEEL, [_step("peel", w.get("via") or "")]
        elif head == form or w.get("via") != "as written" and _fold(code, head) == _fold(code, form):
            depth, how = AS_WRITTEN, [_step("as-written" if head == form else "spelling", w.get("via") or "")]
        elif w.get("via") == "as written":
            note = h.get("note") or ""
            depth, how = FORM, [_step("form-row", "form of %s%s" % (head, " (%s)" % note if note else ""))]
        else:
            depth, how = AS_WRITTEN, [_step("spelling", w.get("via") or "")]
        out.append(_cand(code, h.get("entry"), head, how, depth))
    return out


def _engine_whole(code, form, variety):
    """The engine's candidates (_engine) where its look-up read `form` as one word, else [] (M42: a form it cuts
    into several, Japanese 紙持 into 紙 and 持, is no form of the first piece)."""
    try:
        ws = lookup.look_up(code, form, variety=variety).get("words") or []
    except Exception:           # noqa: BLE001  no dictionary, a refused word: nothing
        return []
    return _engine(code, form, variety) if len(ws) == 1 else []


def _affix_routes(form, L):
    return [r for r in lookup._routes(form, L) if r.kind != "surface"]


def _safe_routes(form, L):
    """The affix routes whose every rule is marked "safe": a route's chain is rebuilt from _routes' own answer (the
    route it was peeled from is the one whose form the same rule turns into it), so _routes itself is not changed."""
    routes = lookup._routes(form, L)
    safe, out = {r.form for r in routes if r.kind == "surface"}, []
    # a language may list one ending twice, unsafe and safe (Italian -mi, -lo, -vi): _routes keeps the first rule
    # that makes a form, so the route is safe where ANY safe rule makes it from a safe form (M8, round one)
    marked = [a for a in (lookup.rules(L).get("affixes") or ()) if a.get("safe")]
    for r in routes:
        if r.kind == "surface":
            continue
        rule = next((a for a in ([r.rule] if (r.rule or {}).get("safe") else []) + marked
                     if any(lookup._peel(p, a) == r.form for p in safe)), None)
        if rule is not None:
            safe.add(r.form)
            out.append(r if rule is r.rule else r._replace(rule=rule))
    return out


def _label(route):
    """What a page shows for a candidate a rule found ("جميع, with ال‑"): the rule's "label", with {stem} and {affix}."""
    rule = route.rule or {}
    lab = rule.get("label")
    if not lab:
        return ""
    return lab.replace("{stem}", route.form).replace("{affix}", rule.get("suffix") or rule.get("prefix") or "")


# ---------------------------------------------------------------- the answer

def _edges(code, form):
    """M34: the form without what is not a letter, a mark or a digit at its edges (ben-, «ben», ben.), except the
    characters the language writes at a word's edge (rules' edge_keep: the apostrophe of Italian po', French l')."""
    keep = rules(code).get("edge_keep") or ""
    ok = lambda ch: unicodedata.category(ch)[0] in "LMN" or ch in keep
    i, j = 0, len(form)
    while i < j and not ok(form[i]):
        i += 1
    while j > i and not ok(form[j - 1]):
        j -= 1
    return form[i:j]


def read_as_two(code, form, *, sources=None, variety=None):
    """M47, THE JOINED WORDS READ AS TWO (the coordinator's ruling (3) of 12-26): where NO dictionary answers the
    typed form by any step, the form split in two where both parts answer in their own right: [first, second] (the
    page shows each part as a word, under one line that says the form was read as two), else None.

    The language's rules say it does this (rules' "split": {"links": [...], "inside": "...", "min": 3}; a language
    without "split" never does):
    - a character that is no letter, mark or digit and that the language does not write inside a word ("inside")
      splits first: ببخشید،من as ببخشید + من (the writer marked the cut: a part of any length); more than two
      pieces is no reading;
    - else the leftmost-longest first part that leaves an answered second part, each of at least "min" letters
      (three), the language's linking elements ("links": German -s-, -es-, -n-, -en-) between them: landeerlaubnis
      as lande + erlaubnis;
    - a part answers where a dictionary writes it, or reaches it by the language's own form steps (as written, a
      variant, a form row: never the analyzer's lemma or a peel, which would read anything as anything)."""
    sp = rules(code).get("split")
    form = _edges(code, (form or "").strip())
    if not sp or not form or find(code, form, sources=sources, variety=variety):
        return None
    n, inside = int(sp.get("min") or 3), sp.get("inside") or ""
    seen = {}

    def answers(part, short=False):
        if part not in seen:
            seen[part] = any(cd["depth"] <= FORM
                             for cd in find(code, part, sources=sources, variety=variety, analyze=False))
        return seen[part] and (short or len(part) >= n)
    word_ch = lambda ch: unicodedata.category(ch)[0] in "LMN" or ch in inside
    if not all(word_ch(ch) for ch in form):
        pieces, cur = [], ""
        for ch in form + " ":
            if word_ch(ch) and ch != " ":
                cur += ch
            elif cur:
                pieces.append(cur)
                cur = ""
        # the writer marked the cut: no length guard here (ببخشید،من: من, I)
        return pieces if len(pieces) == 2 and all(answers(p, short=True) for p in pieces) else None
    links = [""] + sorted(sp.get("links") or (), key=len, reverse=True)
    for i in range(len(form) - n, n - 1, -1):
        first, rest = form[:i], form[i:]
        if not answers(first):
            continue
        for link in links:
            if rest.startswith(link) and answers(rest[len(link):]):
                return [first, rest[len(link):]]
    return None


def find(code, form, *, sources=None, variety=None, analyze=True, forms_too=False):
    """[Candidate] of `form` (see _find); where nothing answers it as typed, the form without what is not a letter
    at its edges (M34: ben- as ben)."""
    got = _find(code, form, sources=sources, variety=variety, analyze=analyze, forms_too=forms_too)
    if not got:
        core = _edges(code, (form or "").strip())
        if core and core != (form or "").strip():
            got = _find(code, core, sources=sources, variety=variety, analyze=analyze, forms_too=forms_too)
    for cd in got:
        cd.pop("named", None)       # M48's note for _shared, never the callers'
    return got


def _find(code, form, *, sources=None, variety=None, analyze=True, forms_too=False):
    """[Candidate] of `form` in every dictionary of `code` (see the module's head for the steps and the stop rule).
    forms_too: an own source that holds the form as written (or by a variant) gives its own form rows beside it --
    French est the word AND a form of être, as owndict.entries' via_forms has always given; a form row is the
    dictionary's own statement, so it is no guess, and the stop rule is about guesses."""
    form = (form or "").strip()
    if not form:
        return []
    raw = form
    if letters is not None:
        # M29: the form in the language's own letters before any step (lib/letters.json "same", "drop": Persian ي
        # is ی, ك is ک, as an Arabic keyboard types them), so that the endings, written in those letters, come off
        # (دزديدين as دزدیدین); the bilingual dictionary's own look-up reads the form as typed, as it always has
        form = letters.fold(code, form) or form
    lc = variety or code
    srcs = _sources(code, sources)
    engine = next((c for k, kind, _x, c in _sources(code, None) if kind == "engine"), None)
    best, known, stopped = {}, False, set()
    for key, kind, x, c in srcs:
        if kind == "engine":
            got = _engine(code, raw, variety)
            if got:
                known = known or min(cd["depth"] for cd in got) <= FORM
                best[key] = got
            continue
        got = _written(code, key, kind, x, c, raw, [])      # as typed: its how says where the spelling differs
        if kind == "own" and form[:1].isupper() and not form.endswith(".") and \
                not any(cd["headword"] == form for cd in got):
            # M27: a word typed with its capital that no entry writes so (Ud, which the fold gives as ud, the oud),
            # whose spelling with a full stop is an abbreviation's entry (Ud., usted): that abbreviation first
            ab = [dict(cd, how=[_step("as-written", "with its full stop")] + cd["how"][1:])
                  for cd in _written(code, key, kind, x, c, form + ".", [])
                  if cd["headword"] == form + "." and (_pos_of(kind, c, cd, None) or "").lower() in _ABBREV]
            if ab:
                ids = {cd["id"] for cd in ab}
                got = ab + [cd for cd in got if cd["id"] not in ids]
        if got and kind == "own" and engine is not None and rules(code).get("form_before_spelling") \
                and not _engine_heads(engine, form) and all(
                (cd["how"] or [{}])[-1].get("step") == "spelling"
                and cd["headword"].casefold() != form.casefold() for cd in got):
            # M10 (round one, 12-25 evening): this source holds the form only through a spelling that changes it
            # (Persian اون: آون, an oven, by the madda fold); the bilingual dictionary says what the form AS WRITTEN
            # is a form of (آن), and holds no word written so itself (آخر, کره, علی are words there, and the spelling
            # here is that word).  That word's entries here come first, the spelling after: nothing is taken away.
            # Not where the bilingual rows lead to the spelling's own entry too (آنها: آن‌ها, which the spelling
            # reached), nor through a row that says only that the form is another spelling of a word (آشکار:
            # آشکارا, "alternative"): a spelling, not a form, and the spelling here is as good
            ids = {cd["id"] for cd in got}
            bil = [cd for cd in _forms(code, key, kind, x, c, form, engine, [])
                   if (cd["how"] or [{}])[-1].get("step") == "bilingual-form"]
            heads = {_fold(code, h) for _e, h, note in _engine_form_heads(engine, form)
                     if not re.fullmatch(_ONLY_A_SPELLING, (note or "").strip())}
            if not any(cd["id"] in ids for cd in bil):
                got = [cd for cd in bil if _fold(code, cd["headword"]) in heads] + got
        read = None             # the word whose analyzer reading chose among this source's candidates
        if not got:
            guesses = []
            for v, why in _variants(lc, form):
                several = "one of several" in why or "unconfirmed" in why     # a guess (letters says so)
                hit = [dict(cd, depth=PEEL if several or cd["depth"] == PEEL else VARIANT,
                            how=[_step("variant", why)] + cd["how"][1:],
                            **({"label": why} if several else {})) for cd in _written(code, key, kind, x, c, v, [])]
                if hit and not several and all(cd["depth"] == VARIANT for cd in hit):
                    got = hit
                    if forms_too and kind == "own" and rules(code).get("analyzer_chooses"):
                        # the variant's own form rows beside it, as the word itself has them (fría: frío), and the
                        # analyzer's reading of the variant choosing among them
                        ids = {cd["id"] for cd in got}
                        got = got + [dict(cd, depth=VARIANT, how=[_step("variant", why)] + cd["how"])
                                     for cd in _own_form_rows(code, key, x, c, v, [], set()) if cd["id"] not in ids]
                        got = _analyzer_choice(code, lc, kind, c, v, got, analyze)
                        read = v
                    break
                guesses += hit         # a spelling that is one of several: every candidate kept, none certain
            got = got or guesses
        if not got:
            got = _forms(code, key, kind, x, c, form, engine, [])
            if analyze and kind == "own" and len({cd["headword"] for cd in got}) > 1 \
                    and rules(code).get("analyzer_chooses_form_rows"):
                # the form rows lead to several words: the analyzer's lemma, as the dictionaries write their words,
                # says which, where it names one of them (کشید: کشیدن, never کشتن); one it names among none of them
                # is no answer (out of a sentence UDPipe reads شوند as کرد#کن)
                lem = set(_lemmas(lc, form))
                got = _chosen([cd for cd in got if cd["headword"] in lem] or got, got)
            if got:
                chosen = _analyzer_choice(code, lc, kind, c, form, got, analyze)
                if not chosen:
                    # the analyzer reads the form as a word of the other class, which this source lacks (Spanish mis,
                    # the determiner): no later step of this source answers for it
                    stopped.add(key)
                got, read = chosen, form
        elif forms_too and kind == "own":
            # the source's OWN form rows only, as the present reader gives them: the engine's form tables beside a
            # word are its conjugation tables' auxiliaries (German haben, a "form" of 8,466 verbs) and pronouns
            ids = {cd["id"] for cd in got}
            got = got + [cd for cd in _own_form_rows(code, key, x, c, form, [], set()) if cd["id"] not in ids]
        stops = not got and analyze and kind == "own" and engine is not None and \
            rules(code).get("bilingual_word_stops") and _engine_heads(engine, form)
        if stops:
            # the bilingual dictionary holds the form as a word of its own (کمان, bow): this source lacks that word,
            # and the analyzer's lemma of another (کم) does not answer for it, unless the bilingual's senses of the
            # two share a word (M28: چیزی "something", چیز "thing, something"); the peel below, the form being
            # known, tries only the rules marked safe
            lems = [l for l in _lemmas(lc, form) if _same_meaning(engine, form, l)]
        if not got and analyze and key not in stopped and (not stops or lems):
            lems = lems if stops else _lemmas(lc, form)
            for li, lemma in enumerate(lems):
                seen = _written(code, key, kind, x, c, lemma, [])
                if not seen and kind == "own" and lemma != form and li == 0:
                    # M44: the analyzer's FIRST lemma, where this source holds it only as a form row of its word
                    # (UDPipe reads Catalan menjem as menj, which Catalan Wiktionary lists as a form of menjar): that
                    # word, by the source's own row -- never a later reading's (Arabic's candidate lemmas: يوشك's
                    # fourth, أَوْشَى, is a form row of آشَى)
                    seen = _own_form_rows(code, key, x, c, lemma, [], set())
                    if len({cd["headword"] for cd in seen}) > 1:
                        seen = []   # rows leading to several words say nothing of which (Arabic's unvowelled lemmas)
                got = [dict(cd, depth=ANALYZER, how=[_step("analyzer", "lemma %s" % lemma)] + cd["how"][1:])
                       for cd in _as_analyzed(kind, c, lemma, _upos(lc, form, lemma), seen)]
                if got and rules(code).get("analyzer_name_is_itself") and \
                        unicodedata.normalize("NFC", lemma).casefold() != unicodedata.normalize("NFC", form).casefold():
                    # a NAME is its own lemma: a lemma the analyzer reads as a name answers nothing for another form,
                    # and no name's entry answers through another lemma (Jane -> Jan, Line -> Lina, Times -> Tim:
                    # the reads of seed 1229)
                    name = (_upos(lc, form, lemma) or "") in ("propn", "name")
                    got = [] if name else [cd for cd in got if _pos_of(kind, c, cd, None) not in ("name", "propn")]
                if got and rules(code).get("analyzer_chooses") and \
                        unicodedata.normalize("NFC", lemma).casefold() != unicodedata.normalize("NFC", form).casefold():
                    # a word that never inflects is no lemma of another form (_UNINFLECTED)
                    got = [cd for cd in got if _pos_of(kind, c, cd, None) not in _UNINFLECTED]
                if got and _VERBAL.get(_upos(lc, form, lemma) or "") and _voice_ending(code, lemma) and \
                        not any(_VERBAL.get(_pos_of(kind, c, cd, None)) for cd in got):
                    # M26: a verb lemma in a voice ending that meets no verb (alın, the forehead, for alınmıştır):
                    # another lemma of the analyzer that meets a verb in any own source answers (yayın ->
                    # yayınlanmak, in KeNet); else the derived
                    # verb or its base (alınmak, almak); a lemma of a closed class (için, for) stays as it is
                    other = any(_VERBAL.get(_pos_of(k2, c2, cd, None))
                                for k_, k2, x2, c2 in srcs if k2 == "own"
                                for l2 in lems if l2 != lemma for cd in _written(code, k_, k2, x2, c2, l2, []))
                    if other:
                        got = []
                        continue
                    if not any(_pos_of(kind, c, cd, None) in _CLOSED_POS for cd in got):
                        got = _voiced(code, key, kind, x, c, lemma) or got
                elif got and rules(code).get("verb_voice"):
                    # the converse: the analyzer's lemma is the base (tanımak) of a form that begins with a derived
                    # verb's stem the dictionary has (tanıtmakla: tanıtmak); the derived verb leads, the base follows
                    got = _derived_verb(code, key, kind, x, c, form, lemma, got)
                if got:
                    break
        if got:
            known = known or min(cd["depth"] for cd in got) <= FORM
            best[key] = _derived(code, key, kind, x, c, _pointed(code, key, kind, x, c, got))
            if read is not None:
                # what the pointers and derivations added is chosen among by the same reading (yeme -> yemek, the
                # verb it is a verbal noun of, never yemek, food)
                best[key] = _analyzer_choice(code, lc, kind, c, read, best[key], analyze) or best[key]
    if not known and engine is not None:
        known = bool(_engine_heads(engine, form) or _engine_form_heads(engine, form))
    L = languages.get_or_default(lc)
    for key, kind, x, c in srcs:
        if key in best or key in stopped or kind == "engine":
            continue
        # THE PEEL, the one guess.  Where no dictionary of the language holds the form (depths 0-2), every route;
        # where one does, only a route of rules the data marks SAFE (a closed clitic or particle whose removal leaves
        # a word: the coordinator's ruling, 12-25) -- each candidate labelled, never certain.
        # a rule that names its parts of speech lands only on an entry of one of them, as lookup's routes do
        # (lookup.pos_allowed): the Persian glide ی of a verb never on بی‌انگیزه, a noun.  A route whose written hits
        # are all refused asks its form rows only once no route has landed (بینداز -> انداز, a noun here and a form
        # row of انداختن), so that a later route's word comes first (میبایست -> بایست, not ایستادن by be-)
        if rules(code).get("peel_capital_needs_apostrophe") and form[:1].isupper() and \
                not re.search(r"['\u2019]", form) and _sentence_tokens(lc, form) is None:
            # a name's ending is written after an apostrophe (Turkish İstanbul'da): a capital with none, that no
            # dictionary holds, is a name it lacks, never a common word with an ending (Kabila: no kabil)
            continue
        jn = lookup._join_rule(L)
        if jn and lookup._fold(form, L) in jn[0]:
            # M25: a word the language writes apart from the word it belongs to (join_next: Persian نمی, the
            # negative continuous prefix of نمی دانم), typed alone, is that prefix: never peeled (نمی is no نم + ی)
            continue
        refused = []
        # M49, THE STOP RULE PER DICTIONARY (the coordinator's ruling of 12-26; where the language's rules say
        # "peel_per_dictionary", as measured: Persian and Turkish, never Arabic, لو -> و): where another dictionary holds the
        # form as a word of its own, this one -- which does not -- is still asked for the base a peel reaches: the safe
        # routes first, as before; then the others, each onto a base whose bilingual senses share a word with the
        # form's (_meant: متشکرم "thanks", متشکر "thankful"; never ایده "idea" onto آید, never شام "dinner" onto شا)
        safe = {r.form for r in _safe_routes(form, L)} if known else set()
        # the base of a derived word is M46's to show, as such (چوبی: چوب, "the base of", never a peel's)
        based = {form[:len(form) - len(e)] for e, _p in rules(code).get("derived_endings") or () if form.endswith(e)}
        routes = _affix_routes(form, L) if not known else _safe_routes(form, L) + (
            [r for r in _affix_routes(form, L) if r.form not in safe and r.form not in based]
            if rules(code).get("peel_per_dictionary") else [])
        for r in routes:
            ok = _pos_check(r, kind, c, engine)
            if known and r.form not in safe:
                ok = _meant(ok, engine, form)
            seen = _written(code, key, kind, x, c, r.form, [])
            # a rule of a class the language names (rules' "peel_as_written": Turkish "name", the ending after a
            # name's apostrophe) leaves a word that is itself the entry, never a form of another (Sisi'ye: no sis)
            alone = (r.rule or {}).get("class") in (rules(code).get("peel_as_written") or ())
            # of the entries the rule allows, the one written exactly as the stem left (_written_so)
            got = _written_so(code, kind, r.form, ok(seen)) if seen else \
                [] if alone else ok(_forms(code, key, kind, x, c, r.form, engine, []))
            if got and seen and forms_too and kind == "own" and not alone:
                # the word left keeps its source's own form rows, as the word itself does (c'est: est and être)
                ids = {cd["id"] for cd in got}
                got = got + [cd for cd in ok(_own_form_rows(code, key, x, c, r.form, [], set())) if cd["id"] not in ids]
            if got:
                itself = (r.rule or {}).get("class") in (rules(code).get("analyzer_itself_after") or ())
                got = _analyzer_choice(code, lc, kind, c, r.form, got, analyze, itself)
            if seen and not got and not alone:
                refused.append((r, ok))
            if got:
                best[key] = _peeled(code, key, kind, x, c, r, got)
                best[key] = _analyzer_choice(code, lc, kind, c, r.form, best[key], analyze, itself) or best[key]
                break
        else:
            for r, ok in refused:
                got = ok(_forms(code, key, kind, x, c, r.form, engine, []))
                if got:
                    best[key] = _peeled(code, key, kind, x, c, r, got)
                    break
        if not best.get(key) and kind == "own" and analyze and rules(code).get("lemma_reduce") and \
                key not in stopped:
            # M33, after the peel (lanciategli: lanciare by the peel, never lanciato by a reduced lemma)
            for lemma in _lemmas(lc, form):
                if not _written(code, key, kind, x, c, lemma, []):
                    best[key] = _reduced(code, key, kind, x, c, lemma)
                    if best[key]:
                        break
        if not best.get(key) and kind == "own" and letters is not None:
            # M36: a form with its accents left off, of a FORM ROW (problemes: problèmes, a form of problème;
            # sabeis: sabéis; Turkish işığa: ışığa), which the letters' accents of headwords never offer; the own
            # source's rows, then the bilingual dictionary's (bakalim: bakalım, a form of bakmak there; M36c)
            for v, _why in letters.accented_forms(lc, form):
                best[key] = [dict(cd, depth=PEEL, how=[_step("variant", "accent: %s" % v)] + cd["how"])
                             for cd in _forms(code, key, kind, x, c, v, engine, [])]
                if best[key]:
                    break
        if not best.get(key) and kind == "own" and len(form) >= 2 and form[-1:].isalpha():
            # M37: the entry written as the form with its edge mark: an abbreviation's full stop (dra: dra.), or the
            # apostrophe the language writes at a word's edge (Italian dell: dell', rules' edge_keep)
            for mark in "." + (rules(code).get("edge_keep") or ""):
                got = [dict(cd, how=[_step("as-written", "with %s" % mark)] + cd["how"][1:])
                       for cd in _written(code, key, kind, x, c, form + mark, [])
                       if _fold(code, cd["headword"]) == _fold(code, form + mark) and cd["headword"].endswith(mark)
                       and (mark != "." or (_pos_of(kind, c, cd, None) or "").lower() in _ABBREV)]
                if got:
                    best[key] = got
                    break
        if not best.get(key) and kind == "own" and rules(code).get("enclitics"):
            best[key] = _enclitic(code, key, kind, x, c, form)
        if not best.get(key) and kind == "own" and rules(code).get("abbrev_plural"):
            # M35: an abbreviation's plural (cds: CD), its stem in capitals an all-capital abbreviation's headword
            for end in rules(code)["abbrev_plural"]:
                stem = form[:len(form) - len(end)].upper()
                if form.lower().endswith(end) and len(stem) >= 2 and stem.isupper():
                    best[key] = [dict(cd, depth=PEEL, how=[_step("peel", "the plural -%s of %s" % (end, stem))]
                                      + cd["how"][1:])
                                 for cd in _written(code, key, kind, x, c, stem, [])
                                 if cd["headword"] == stem and (_pos_of(kind, c, cd, None) or "").lower() in _ABBREV]
                    if best[key]:
                        break
        if not best.get(key) and kind == "own" and key not in stopped and rules(code).get("derived_endings"):
            best[key] = _base_of_derived(code, key, kind, x, c, form, engine)
        if not best.get(key) and kind == "own" and engine is not None and rules(code).get("bilingual_compound"):
            best[key] = _compound(code, key, kind, x, c, form, engine)
        if not best.get(key) and kind == "own" and rules(code).get("spoken_step") and \
                not getattr(_SENT, "spoken", False):
            best[key] = _spoken(code, key, form, analyze)
    _shared(code, srcs, best, stopped, (lambda: _engine_whole(code, raw, variety)) if engine is not None else None)
    got = [cd for key, _kind, _x, _c in srcs for cd in best.get(key, ())]
    if analyze and _named_in_sentence(lc, form):
        # A NAME IN ITS SENTENCE: where the word's sentence reads it as a name of its own (PROPN, its lemma the word),
        # only an entry of the word as written answers for it, never a common word reached by a form row, a lemma or
        # a peel (Turkish Obama -> oba, Persian مارتین -> مار, German Babak -> Bubatz: the reads of 12-25).  Only
        # where the caller gives the sentence (in_sentence): the bare word is read as before
        got = [cd for cd in got if (cd["how"] or [{}])[-1].get("step") in ("as-written", "spelling", "redirect")]
    return got


def _base_of_derived(code, key, kind, x, c, form, engine):
    """M46, THE BASE OF A DERIVED WORD (the coordinator's ruling of 12-26): where this source has no entry for the
    form, an ending of the language's closed list of derivational endings (rules' "derived_endings": [[ending,
    [part of speech, ...]], ...]) taken off leaves a base WRITTEN EXACTLY here, of at least three letters and of one
    of the parts of speech the ending makes words from: that entry, as the base of a derived word (Persian چوبی,
    "wooden": چوب; موفقیت: موفق) -- whether or not another dictionary holds the form as a word of its own.  Where the
    language has a bilingual dictionary, the base must be a word of it too: شوروی, Soviet, is no derived word of
    شورو, a kid's hide, which the bilingual does not know (the two-reader read of 12-26)."""
    for end, poss in rules(code)["derived_endings"]:
        base = form[:len(form) - len(end)]
        if not form.endswith(end) or len(base) < 3:
            continue
        if engine is not None:
            try:
                if not engine.execute("SELECT 1 FROM entry WHERE headword = ? LIMIT 1", (base,)).fetchone():
                    continue
            except sqlite3.Error:
                continue
        got = [cd for cd in _written(code, key, kind, x, c, base, [])
               if cd["headword"] == base and (_pos_of(kind, c, cd, None) or "").lower() in poss]
        if got:
            return [dict(cd, depth=PEEL, how=[_step("base", "the base of %s, with -%s taken off" % (form, end))]
                         + cd["how"][1:]) for cd in got]
    return []


def _shared(code, srcs, best, stopped, engine_cands=None):
    """M41, EVERY DICTIONARY IN ITS OWN RIGHT (the owner, 12-25; the coordinator's ruling of 12-26 on the dictdoor
    lane's red, Turkish evler): a word any dictionary of the language reached for the form, by any step, is asked of
    EVERY other dictionary too, as that dictionary writes its words -- the word itself, written exactly so (a capital
    is a name), or the entries its own form rows of that word lead to -- after its own answers: Wiktionary lists evler
    as a form of ev, KeNet holds ev and no form rows, and shows its ev; and a word a dictionary NAMES as the form's
    word where it lacks that word itself (M48: a pointer with nowhere to go in its own source).  Not a source whose analyzer reading stopped it
    (the class it lacks), nor the engine (the bilingual dictionary of the reader, not a door source); the bilingual
    dictionary read as a door source (owndict's bilingual=True) takes part as any other.  WHERE NO OWN SOURCE
    ANSWERS, the engine's words (M42): its form rows stop the own sources' peel all the same (the stop rule), so the
    words they reach are asked of the own sources (Turkish nedir, a form of ne in the bilingual dictionary: KeNet's
    and Wiktionary's ne), the engine asked where the caller leaves it out (the door, engine_cands).  Never where an
    own source answers (the engine's form rows carry its paradigm tables: German ich, a "form" of er and du), and
    never the engine's peel, its guess."""
    heads = []
    for key, kind, _x, _c in srcs:
        for cd in best.get(key, ()) if kind != "engine" else ():
            for h in [cd["headword"]] + list(cd.get("named") or ()):
                if h not in [h2 for h2, _d in heads]:
                    heads.append((h, cd["depth"]))
    if not heads and engine_cands:
        # NO OWN SOURCE ANSWERS: then the engine's words (its as-written and its form rows, never its peel), where its
        # look-up read the form as ONE word (never the pieces it cuts a Japanese アハハハ or 紙持 into).  Only then: a
        # source that answers holds the word in its own right, and the engine's form rows carry its paradigm tables
        # (German ich, a "form" of er and du)
        heads = [(h, FORM) for h in dict.fromkeys(cd["headword"] for cd in engine_cands() if cd["depth"] <= FORM)]
        bilingual = True
    else:
        bilingual = False
    if not heads:
        return
    for key, kind, x, c in srcs:
        if kind == "engine" or key in stopped:
            continue
        mine = list(best.get(key, ()))
        ids, have = {cd["id"] for cd in mine}, {cd["headword"] for cd in mine}
        add = []
        for h, depth in heads:
            if h in have:
                continue
            got = [cd for cd in _written(code, key, kind, x, c, h, []) if cd["headword"] == h]
            if not got and kind == "own" and not bilingual:
                # the bilingual's word as written only: never through this source's form rows of it, where the
                # bilingual's part of speech no longer holds (Arabic الحرب: حرب, the noun, is a form row of حَرَّبَ)
                got = _own_form_rows(code, key, x, c, h, [], set())
            for cd in got:
                if cd["id"] not in ids:
                    ids.add(cd["id"])
                    add.append(dict(cd, depth=max(depth, cd["depth"]),
                                    how=[_step("shared", "%s, which another dictionary of the language reached" % h)]
                                    + cd["how"]))
        if add:
            best[key] = mine + add


# THE ORDER THE DICTIONARY DOOR SHOWS (a0.8.7, the read of seed 1231): the analyzer's part of speech of a CLOSED class,
# in the entries' words (an auxiliary is its verb's entry); a letter's or a symbol's entry is no word's
_CLOSED = {"adp": ("adp", "prep", "postp", "contraction"), "cconj": ("cconj", "sconj", "conj"),
           "sconj": ("cconj", "sconj", "conj"), "det": ("det", "article"), "pron": ("pron",),
           "aux": ("verb", "aux"), "part": ("part", "particle")}
_LETTER = frozenset(("sym", "symbol", "letter", "character"))
_ABBREV = frozenset(("abbrev", "abbreviation", "initialism", "acronym", "contraction symbol"))


def shown_order(code, form, entries):
    """THE ORDER IN WHICH THE DOOR SHOWS `entries` of the typed word `form` (owndict.entries(quoted=True) under the new
    lookup): the same entries, nothing added or lost, ordered by three properties, in turn: (1) where the installed
    analyzer reads the word, alone or as another lemma, as a word of a closed class (a preposition, a conjunction,
    an article, a pronoun, an auxiliary, a particle), the entries of that lemma and class first (Spanish y, the
    conjunction before the letter; Italian sono, essere the verb before sono the noun); (2) a letter's entry (one
    character) after every word's; (3) an entry written as the word before one reached through a spelling that
    changes more than its capitals (Persian از before آز), the two trading places only with each other, and a
    spelling of marks alone before one that changes a letter (امّا before آما).  An
    abbreviation's entry, and a letter's name where the language's rules say how one reads ("letter_name"), go with
    the letters (M12).  Otherwise
    the order find gave."""
    if len(entries) < 2:
        return entries
    try:
        lemmas = [form] + [l for l in _lemmas(code, form) if l != form]
    except Exception:           # noqa: BLE001  an analyzer that breaks is not there
        lemmas = [form]
    closed = []
    for l in lemmas:
        u = (_upos(code, form, l) or "").lower()
        if u in _CLOSED:
            ps = _CLOSED[u]
            if u == "pron" and rules(code).get("lone_pronoun_keeps_adjective") and any(_fold(code, e.get("headword") or "") == _fold(code, l) and
                                   (e.get("pos") or "").lower() == "pron" for e in entries):
                # M50, where the rules say "lone_pronoun_keeps_adjective" (Spanish, French, Catalan, as measured;
                # never Italian, 10 better and 7 worse, nor German): a lone word read as a pronoun is as often its
                # determiner, which these dictionaries write as the same word's adjective (Catalan aquest, Spanish
                # mucho): that entry keeps its dictionary place beside the pronoun's, never after it
                ps = ps + ("adj", "det")
            closed.append((_fold(code, l), ps))

    named = rules(code).get("letter_name")

    def letter(e):
        # a letter's entry: of a letter's part of speech AND one character (Persian tags حرف, its function words, sym);
        # an abbreviation's (Italian ha, the hectare's symbol, after avere); one whose first sense the language's data
        # names a letter's name (rules' "letter_name": Spanish ve, the letter, after ir and ver)
        pos = (e.get("pos") or "").lower()
        if (e.get("headword") or "") == form + ".":
            return False            # M27: the abbreviation the word typed without its full stop is (Ud: Ud.)
        if pos in _LETTER and len(e.get("headword") or "") == 1 or pos in _ABBREV:
            return True
        s0 = (e.get("senses") or [{}])[0] or {}
        first = s0.get("definition") or s0.get("gloss") or ""
        return bool(named and re.search(named, first))

    def rank(e):
        pos = (e.get("pos") or "").lower()
        hw = _fold(code, e.get("headword") or "")
        return (0 if not closed or any(hw == l and pos in ps for l, ps in closed) else 1, 1 if letter(e) else 0)
    got = [e for _i, e in sorted(enumerate(entries), key=lambda ie: (rank(ie[1]), ie[0]))]
    # as written before a spelling, among those two alone (each keeps the other entries' places): a spelling that
    # changes more than the capitals (Persian آز, marks; never German Schule for schule, a case the door cannot tell)
    def spelled(e):
        steps = [h.get("step") for h in e.get("how") or ()]
        if "spelling" not in steps:
            return None if "as-written" not in steps or len(steps) > 1 else 0
        hw = e.get("headword") or ""
        if hw.casefold() == form.casefold():
            return None
        # a spelling that only adds or takes off marks (Persian امّا for اما) before one that changes a letter (آما,
        # the madda fold: M17, the read of seed 1233)
        bare = lambda t: "".join(ch for ch in unicodedata.normalize("NFC", t) if unicodedata.category(ch) != "Mn")
        return 0.5 if bare(hw).casefold() == bare(form).casefold() else 1
    for group in dict.fromkeys(rank(e) for e in got):       # within one rank only: (1) and (2) come first
        slots = [k for k, e in enumerate(got) if rank(e) == group and spelled(e) is not None]
        part = sorted((got[k] for k in slots), key=spelled)
        for k, e in zip(slots, part):
            got[k] = e
    return _case_by_corpus(code, form, got)


# THE COMMONER WORD FIRST (a0.8.7, the UI review's می‌روم: رُفتن "to sweep" shown before رفتن "to go").
# The short vowels a headword's marks write, and the letters a romanisation writes them with.
_MARK_VOWEL = {"\u064e": "a", "\u0650": "i", "\u064f": "u"}
_SOUND_VOWEL = {"a": "a", "e": "i", "i": "i", "o": "u", "u": "u"}


def _marks_deny(headword, sound):
    """Do the vowel marks `headword` writes contradict the romanisation `sound`: its short vowels, in order, are not
    among the sound's vowels (رُفْتَن against raftan)?  A headword with no such mark contradicts nothing."""
    t = "".join(ch for ch in unicodedata.normalize("NFD", sound.lower()) if unicodedata.category(ch) != "Mn")
    # ey and ow are the diphthongs a mark writes as fatha (وَی: vey, دَور: dowr) as well as by their own letter
    heard = iter([{_SOUND_VOWEL[ch]} | ({"a"} if t[i + 1:i + 2] in ("y", "w") else set())
                  for i, ch in enumerate(t) if ch in _SOUND_VOWEL])
    return any(not any(_MARK_VOWEL[ch] in v for v in heard) for ch in unicodedata.normalize("NFC", headword) if ch in _MARK_VOWEL)


def witnesses(code, form):
    """(the analyzer's lemmas, the bilingual dictionary's lemmas) for `form` standing
    alone, each in its source's own order; a source that is not installed, or that reads the form as several words,
    says nothing."""
    read, told = [], []
    with contextlib.suppress(Exception):
        import analyzer
        r = analyzer.analyze(code, form) if analyzer.available(code) else None
        if r is not None and r.ok and len(r.tokens) == 1:
            read = [l for l in r.tokens[0].lemmas() if l]
    with contextlib.suppress(Exception):
        import lookup
        r = lookup.look_up(code, form) if lookup.available(code) else None
        ws = [w for w in (r or {}).get("words") or () if w.get("hits")]
        if len(ws) == 1:
            told = [h.get("headword") or "" for h in ws[0]["hits"] if h.get("headword")]
    return read, told


def _sounds(code, headword):
    """The romanisations of the bilingual dictionary's entries of `headword` as a page writes it, without marks, in
    the dictionary's order (رفتن: raftan, ruftan; "" where an entry gives none)."""
    with contextlib.suppress(Exception):
        import lookup
        c = lookup._conn(code)
        bare = "".join(ch for ch in unicodedata.normalize("NFC", headword) if unicodedata.category(ch) != "Mn")
        return [r[0] or "" for r in c.execute("SELECT translit FROM entry WHERE headword = ? ORDER BY id", (bare,))]
    return []


# How many times commoner than a lemma its written form may be before the form is some other word (garten, against
# garen): the 287 judged moves of 2026-12-26 went from 237 better and 24 worse to 217 and 9
_RARER = 3


def _too_rare(code, form, lemma):
    """Does the installed frequency list put `lemma` more than _RARER times rarer than `form`?  False with no list,
    or where the list has not the form."""
    with contextlib.suppress(Exception):
        import glossing
        at = glossing._rank(code, form) or glossing._rank(code, form.lower())
        return bool(at) and (glossing._rank(code, lemma) or glossing._rank(code, lemma.lower()) or 10 ** 9) > _RARER * at
    return False


def commoner_first(code, form, entries, said=None):
    """THE ORDER A PAGE SHOWS one dictionary's `entries` in where the written word `form`, alone, leads to several
    lemmas: the commoner lemma's entries first, the others in the order given; the same entries, nothing added or
    lost.  One rule for every language, by what is installed:
      (1) the analyzer and the bilingual dictionary, each reading the word alone in its own order, name the same
          one of these lemmas first: that one (either alone is wrong too often), but never past the word itself where
          the installed frequency list shows that lemma far rarer than the word (_too_rare: garten, garen);
      (2) lemmas that differ only in marks (رُفْتَن, رفتن), which neither can tell apart: the first whose marks do
          not contradict the sound of the bilingual dictionary's first entry (raftan), unless two entries or more bear
          out the marks shown (کُل, "all", beside کَل, "bald").
    With no evidence, or where the language's rules say "commoner_first": false (Hindi: 6 of 8 moves wrong), the
    order given.  `said`: witnesses(code, form), asked once by a caller with several
    dictionaries.  FOR A PAGE ONLY (lib/dictdoor.py's search): never in find or
    owndict.entries, whose order the glossing engine reads."""
    heads = list(dict.fromkeys(e.get("headword") or "" for e in entries))
    if len(heads) < 2 or rules(code).get("commoner_first") is False:
        return entries
    kin = lambda l: [h for h in heads if _fold(code, h) == _fold(code, l)]
    marked = lambda l: any(ch in _MARK_VOWEL for ch in unicodedata.normalize("NFC", l))

    def named(lemmas):          # the first of a source's lemmas that is among these: itself where it says its vowels
        for l in lemmas:
            k = kin(l)
            if k:
                return [l] if l in k and marked(l) else k
        return []
    read, told = said if said is not None else witnesses(code, form)
    a, b = named(read), named(told)
    both = [h for h in a if h in b]
    first = heads[0] if not both or heads[0] in both else both[0]
    if first != heads[0] and heads[0].casefold() == form.casefold() and _too_rare(code, form, first):
        return entries
    twins = [first] + [h for h in kin(first) if h != first]
    if len(twins) > 1 and any(marked(h) for h in twins):
        sounds = _sounds(code, first)
        if sounds and sounds[0] and not (len(both) == 1 and marked(both[0])) and \
                sum(1 for x in sounds if x and not _marks_deny(first, x)) < 2:
            first = next((h for h in twins if not _marks_deny(h, sounds[0])), first)
    if first == heads[0]:
        return entries
    return [e for e in entries if (e.get("headword") or "") == first] + \
           [e for e in entries if (e.get("headword") or "") != first]


_CASE = {}


def _capital_share(code, form):
    """How the language's own sentences write `form` in the middle of a sentence: the share with a capital, of up to
    300 sentences of an installed pair database (corpus/<key>-*.db, the language the source side, or *-<key>.db the
    target), the first word of a sentence left out; None where none is installed or none holds the word."""
    k = (code, form)
    if k in _CASE:
        return _CASE[k]
    import corpus
    key = languages.get_or_default(code).key
    share = None
    try:
        names = sorted(os.listdir(corpus.CORPUS_DIR))
    except OSError:
        names = []
    dbs = [(n, "src") for n in names if n.startswith(key + "-") and n.endswith(".db") and n.count(".") == 1] + \
          [(n, "dst") for n in names if n.endswith("-%s.db" % key) and n.count(".") == 1]
    for name, side in dbs:
        try:
            c = sqlite3.connect("file:%s?mode=ro" % os.path.join(corpus.CORPUS_DIR, name), uri=True)
            ids = [r[0] for r in c.execute("SELECT pair_id FROM tok WHERE word = ? LIMIT 300", (form.casefold(),))]
            cap = low = 0
            if ids:
                rx = re.compile(r"(?<!\w)(%s)(?!\w)" % re.escape(form), re.I)
                for (t,) in c.execute("SELECT %s FROM pair WHERE id IN (%s)" % (side, ",".join(map(str, ids)))):
                    for m in rx.finditer(t or ""):
                        before = t[:m.start()].rstrip()
                        if not before or before[-1] in ".!?:\"\u201e\u00ab\u00bb\u2013-":
                            continue
                        if m.group(1)[:1].isupper():
                            cap += 1
                        else:
                            low += 1
            c.close()
        except sqlite3.Error:
            continue
        if cap + low:
            share = cap / (cap + low)
            break
    _CASE[k] = share
    return share


def _case_by_corpus(code, form, got):
    """M18 (round three): a word typed in lower case in a language whose rules say case_by_corpus (German, where a
    noun is written with its capital): where the language's sentences write it in lower case more often than not
    (neue, jemanden), its lower-case headwords go first, before the nouns its capital reaches (Neue, Jemand); where
    they write it with a capital (schule), or no database is installed, the order as it was."""
    if not rules(code).get("case_by_corpus") or len(got) < 2 or form != form.lower():
        return got
    low = [e for e in got if (e.get("headword") or "")[:1].islower()]
    if not low or (got[0].get("headword") or "")[:1].islower():
        return got
    share = _capital_share(code, form)
    if share is None or share >= 0.5:
        return got
    ids = {id(e) for e in low}
    return low + [e for e in got if id(e) not in ids]


def _named_in_sentence(code, form):
    """Does the word's sentence (in_sentence) read it as a name of its own: PROPN, its lemma the word itself?"""
    toks = _sentence_tokens(code, form)
    if not toks:
        return False
    n = lambda t: unicodedata.normalize("NFC", t or "").casefold()
    for t in toks:
        sel = n((t.get("selection") or {}).get("lemma"))
        for w in t.get("words") or ():
            if (w.get("upos") or "").lower() == "propn" and n(w.get("lemma")) in (n(form), sel) and sel == n(form):
                return True
    return False


def unit(code, words, *, sources=None):
    """A phrase or compound whose every part resolves: [Candidate] of the whole as written where a source holds it,
    else one candidate per part ({"part": i}) where every part has one, else []."""
    words = [w for w in (words or []) if w]
    if not words:
        return []
    whole = find(code, " ".join(words), sources=sources)
    if whole:
        return whole
    parts = []
    for i, w in enumerate(words):
        got = find(code, w, sources=sources)
        if not got:
            return []
        parts += [dict(cd, part=i, how=cd["how"] + [_step("unit", " ".join(words))]) for cd in got]
    return parts
