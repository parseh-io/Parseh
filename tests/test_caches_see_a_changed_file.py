# SPDX-License-Identifier: GPL-3.0-or-later
"""Does the glossing engine see a file that changed under it?

Each test reads, changes a file the way a person's action changes it, and reads again, in a process of its own.
  - A dictionary is installed or rebuilt (Settings): a whole new dict/<code>.db is built aside and put in place
    with os.replace, as lib/getdict.py and lib/owndict.py put one.
  - A frequency list or the synonyms table is fetched again: a new file in the same way.
  - The analyzer is installed: the backend's model appears, then analyzer.clear_cache(), as getanalysis's end does.
  - The sentence model is installed: glossmodel.sentence() answers where it answered None.
A table under lib/lang/ is not a person's action and is not changed here.

test_<cache> asserts the second read sees the change; it is red where a module-level cache keeps the first file's
answer for the rest of the process.  test_<cache>_fresh empties every module-level cache before the second read, as
a new process would have them, and asserts the same answer: green, it shows the expectation is what the file says.
Everything happens in a temporary tree; nothing of the checkout is written.  The cases call the engine's own
functions (not a whole sentence through the reader), each the one function that reads its cache.
"""
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.path.join(ROOT, "lib")
CONTROL = False
TMP = lookup = languages = None


def install(code, entries, translations=()):
    """dict/<code>.db as `entries` say: [(headword, pos, sense, sense_tags, [(form, note), ...])], ids from 1;
    `translations` [(entry_id, line, sense, lang, word)].  Built aside, then os.replace'd in."""
    dest = lookup.path_for(code)
    part = dest + ".part"
    if os.path.exists(part):
        os.unlink(part)
    c = sqlite3.connect(part)
    c.executescript(lookup.SCHEMA)
    c.execute("INSERT INTO meta VALUES ('format', ?)", (str(lookup.DB_FORMAT),))
    c.execute("INSERT INTO meta VALUES ('language', ?)", (code,))
    for i, (h, pos, sense, tags, forms) in enumerate(entries, 1):
        c.execute("INSERT INTO entry (id, headword, pos, sense, sense_tags) VALUES (?,?,?,?,?)", (i, h, pos, sense, tags))
        for f, note in forms:
            c.execute("INSERT INTO form (form, entry_id, note) VALUES (?,?,?)", (f, i, note))
    for eid, line, sense, lang, word in translations:
        c.execute("INSERT INTO translation (entry_id, line, heading, sense, lang, word, folded) VALUES (?,?,0,?,?,?,?)",
                  (eid, line, sense, lang, word, word.casefold()))
    c.commit()
    c.close()
    time.sleep(0.01)
    os.replace(part, dest)
    _installs[0] += 1
    if CONTROL and _installs[0] > 1:
        empty_all()


_installs = [0]


def empty_all():
    """The control: every module-level cache of every loaded lib module emptied, as a new process would have them."""
    import functools
    import collections as _c
    for m in list(sys.modules.values()):
        f = getattr(m, "__file__", "") or ""
        if not f.startswith(os.path.abspath(LIB)):
            continue
        for k, v in list(vars(m).items()):
            if isinstance(v, functools._lru_cache_wrapper):
                v.cache_clear()
            elif k.startswith("_") and k.isupper() and isinstance(v, (dict, _c.OrderedDict, set)) \
                    and k not in ("_RULES", "_IPA", "_PATTERNS", "_POINTERS", "_BACKENDS"):
                v.clear()


def norm(x):
    if isinstance(x, dict):
        return {k: norm(v) for k, v in sorted(x.items())}
    if isinstance(x, (set, frozenset)):
        return sorted(norm(v) for v in x)
    if isinstance(x, sqlite3.Row):
        return [norm(v) for v in tuple(x)]
    if isinstance(x, (list, tuple)):
        return [norm(v) for v in x]
    return x


CASES = {}


def case(f):
    CASES[f.__name__] = f
    return f


# ---------------------------------------------------------------- dict/<code>.db, keyed by language or word
@case
def lookup_NUQTA():
    L = languages.get_or_default("hi")
    install("hi", [("घर", "noun", "house", "", [])])
    a = lookup._nuqta_spellings(L)
    install("hi", [("घर", "noun", "house", "", []), ("ज़रा", "adv", "a little", "", [])])
    return a, lookup._nuqta_spellings(L), {"जरा": ["ज़रा"]}


@case
def lookup_TEXT_MARKED():
    L = languages.get_or_default("ar")
    drop = "[\u064b-\u0652]"
    install("ar", [("بيت", "noun", "house", "", [])])
    a = lookup._marked_spellings(L, drop)
    install("ar", [("بيت", "noun", "house", "", []), ("كَتَبَ", "verb", "to write", "", [])])
    return a, lookup._marked_spellings(L, drop), {"كتب": ["كَتَبَ"]}


@case
def glossforms_ENTRY_CACHE():
    import glossforms
    install("it", [("cane", "noun", "dog", "", [])])
    a = glossforms._entries("it", "casa", "noun")
    install("it", [("casa", "noun", "house", "", [])])
    return a, glossforms._entries("it", "casa", "noun"), [[1, ""]]


@case
def glossforms_FORMS_CACHE():
    import glossforms
    install("it", [("cane", "noun", "dog", "", [("cani", "plural")])])
    a = glossforms._rows("it", 1)
    install("it", [("casa", "noun", "house", "", [("case", "plural")])])      # a rebuild: id 1 is another word now
    return a, glossforms._rows("it", 1), [["case", "plural"]]


@case
def glossforms_FORMSET_CACHE():
    import glossforms
    install("it", [("casa", "noun", "house", "", [("case", "plural")])])
    a = glossforms._formset("it", "casa", "noun")
    install("it", [("casa", "noun", "house", "", [("case", "plural"), ("casette", "diminutive plural")])])
    return a, glossforms._formset("it", "casa", "noun"), sorted({"case", "casette"})


@case
def glossforms_own_senses():
    import glossforms
    install("it", [("urlare", "verb", "to shout", "", [])])
    a = glossforms._own_senses("it")
    install("it", [("gridare", "verb", "to shout", "", [])])
    return a, glossforms._own_senses("it"), {"shout": ["gridare"]}


@case
def glossforms_fa_zwnj_headword():
    import glossforms
    install("fa", [("خانه", "noun", "house", "", [])])
    a = glossforms._fa_zwnj_headword("میخواهم")
    install("fa", [("خانه", "noun", "house", "", []), ("می\u200cخواهم", "verb", "I want", "", [])])
    return a, glossforms._fa_zwnj_headword("میخواهم"), "می\u200cخواهم"


@case
def glossing_FORMS():
    import glossing
    install("en", [("go", "verb", "to move", "", [])])
    a = glossing._form("en", "go", "verb", {"past"})
    install("en", [("go", "verb", "to move", "", [("went", "past")])])
    return a, glossing._form("en", "go", "verb", {"past"}), "went"


@case
def glossing_VARS():
    import glossing
    install("it", [("dire", "verb", "to say", "", [("dico", "first-person singular present")])])
    a = glossing._variants("it", "dire")
    install("it", [("dire", "verb", "to say", "", [("dico", "first-person singular present"),
                                                    ("dissi", "first-person singular past historic")])])
    return a, glossing._variants("it", "dire"), sorted({"dire", "dico", "dissi"})


@case
def glossing_VULGAR():
    import glossing
    install("en", [("blast", "noun", "explosion", "", [])])
    a = glossing._vulgar("en", "blast")
    install("en", [("blast", "noun", "damn", "vulgar", [])])
    return a, glossing._vulgar("en", "blast"), True


@case
def glossing_IT_ADJ():
    import glossing
    install("it", [("casa", "noun", "house", "", [])])
    a = glossing._it_adjective("belle")
    install("it", [("bello", "adj", "beautiful", "", [("belle", "feminine plural")])])
    return a, glossing._it_adjective("belle"), "bello"


@case
def glossing_EN_LEMMAS():
    import glossing
    install("en", [("house", "noun", "a building", "", [])])
    a = glossing._lemmas_of("en", "went")
    install("en", [("house", "noun", "a building", "", []), ("go", "verb", "to move", "", [("went", "past")])])
    return a, glossing._lemmas_of("en", "went"), sorted({"went", "go"})


@case
def glossphrase_IT_LEMMA():
    import glossphrase
    install("it", [("casa", "noun", "house", "", [])])
    a = glossphrase._it_lemma("dissi")
    install("it", [("dire", "verb", "to say", "", [("dissi", "first-person singular past historic")])])
    return a, glossphrase._it_lemma("dissi"), "dire"


@case
def glosssense_HEADS():
    import glosssense
    install("en", [("house", "noun", "a building", "", [])])
    a = glosssense._en_heads("went")
    install("en", [("go", "verb", "to move", "", [("went", "past")])])
    return a, glosssense._en_heads("went"), ["go"]


@case
def glossendings_FA_PRESENT_STEMS():
    import glossendings
    L = languages.get_or_default("fa")
    install("fa", [("خواندن", "verb", "to read", "", [])])
    a = glossendings._fa_two_way(L, "میخواند", "خواندن")
    install("fa", [("خواندن", "verb", "to read", "", [("خوان", "present stem")])])
    return a, glossendings._fa_two_way(L, "میخواند", "خواندن"), "3sg"


@case
def glossline_NAMES():
    import glossline
    install("it", [("Roma", "noun", "a city", "", [])])
    a = glossline._a_name("Roma", "it")
    install("it", [("Roma", "name", "Rome", "", [])])
    return a, glossline._a_name("Roma", "it"), True


@case
def glossback_index():
    import glossback
    install("it", [("casa", "noun", "house", "", [])])
    a = sorted(glossback.index("it"))
    install("it", [("casa", "noun", "house", "", []), ("cane", "noun", "dog", "", [])])
    return a, sorted(glossback.index("it")), sorted(["house", "dog"])


@case
def pivotrank_ROWS():
    import pivotrank
    install("en", [("house", "noun", "a building", "", [])])
    a = pivotrank._en_entries("go")
    install("en", [("go", "verb", "to move", "", [])])
    return a, pivotrank._en_entries("go"), [[1, "verb", [""]]]


@case
def pivotrank_TAGS():
    import pivotrank
    install("en", [("house", "noun", "a building", "", [])], [(1, 0, "a building", "it", "casa")])
    a = pivotrank._tables("house", "it")
    install("en", [("house", "noun", "a building", "", [])], [(1, 0, "a building", "it", "magione")])
    return a, pivotrank._tables("house", "it"), [[1, 0, "noun", 0, "a building", "magione", ""]]


@case
def pivotrank_FOLD():
    import pivotrank
    import collections
    install("en", [("house", "noun", "a building", "", [])])
    a = pivotrank._fold(collections.Counter({"went": 1}))
    install("en", [("go", "verb", "to move", "", [("went", "past")])])
    return a, pivotrank._fold(collections.Counter({"went": 1})), {"go": 1, "went": 1}


@case
def glosslexicon_EN_CACHE():
    import glosslexicon
    install("en", [("house", "noun", "a building", "", [])], [(1, 0, "a building", "it", "casa")])
    a = glosslexicon._en_rows("house", "it")
    install("en", [("house", "noun", "a building", "", [])], [(1, 0, "a building", "it", "magione")])
    return a, glosslexicon._en_rows("house", "it"), [[1, 0, "a building", "magione"]]


# ---------------------------------------------------------------- the frequency list (corpus/<key>.freq.txt)
@case
def glossing_FREQ():
    import corpus
    import glossing
    corpus.CORPUS_DIR = os.path.join(TMP, "corpus")
    os.makedirs(corpus.CORPUS_DIR)
    p = os.path.join(corpus.CORPUS_DIR, "it.freq.txt")
    open(p + ".part", "w").write("casa 10\ncane 5\n")
    os.replace(p + ".part", p)
    a = glossing._rank("it", "cane")
    open(p + ".part", "w").write("cane 10\ncasa 5\n")
    os.replace(p + ".part", p)
    if CONTROL:
        empty_all()
    return a, glossing._rank("it", "cane"), 1


# ---------------------------------------------------------------- the synonyms table (mt/synonyms.en.json)
def _syn_file(table):
    import json
    import getsyn
    getsyn.MT_DIR = os.path.join(TMP, "mt")
    os.makedirs(getsyn.MT_DIR, exist_ok=True)
    p = os.path.join(getsyn.MT_DIR, "synonyms.en.json")
    with open(p + ".part", "w", encoding="utf-8") as f:
        json.dump({"stem": getsyn.STEM_RULES, "synonyms": table}, f)
    os.replace(p + ".part", p)
    if CONTROL and _installs[0]:
        empty_all()
    _installs[0] += 1


@case
def glosssense_SYN():
    import glosssense
    _syn_file({})
    a = glosssense._syn("big")
    _syn_file({"big": ["larg"]})
    return a, glosssense._syn("big"), ["larg"]


@case
def glossagree_SYN():
    import glossagree
    _syn_file({})
    a = glossagree._syn_table()
    _syn_file({"big": ["larg"]})
    return a, glossagree._syn_table(), {"big": ["larg"]}


# ---------------------------------------------------------------- the analyzer installed while it runs
def _fake_udpipe(flag, lemmas):
    import analyzer

    class B:
        name = "udpipe"

        def languages(self):
            return ("fa",)

        def status(self, code):
            u = os.path.exists(flag)
            return {"package": u, "resource": u, "usable": u, "loaded": u, "version": "fake", "resource_id": "fake",
                    "why": ""}

        def analyze(self, code, text, syntax=False, context=""):
            toks = []
            for i, (a, b) in enumerate(analyzer.source_tokens(text)):
                sf = text[a:b]
                w = analyzer.Word(id="s0.w%d" % (i + 1), token="t%d" % i, source="udpipe", status=analyzer.CONTEXTUAL,
                                  lemma=lemmas.get(sf, sf), upos="VERB", start=a, end=b, surface=sf)
                toks.append(analyzer.Token(id="t%d" % i, start=a, end=b, surface=sf, sentence="s0", words=(w,)))
            return analyzer.Result(language=code, text=text, outcome=analyzer.OK, backend="udpipe",
                                   sentences=(("s0", 0, len(text)),), tokens=tuple(toks))
    analyzer.reset([B()])


def _analyzer_installed(flag):
    import analyzer
    open(flag, "w").close()
    analyzer.clear_cache()                  # what getanalysis._work's end does after an install
    if CONTROL:
        empty_all()


@case
def resolve_LEMMAS():
    import resolve
    flag = os.path.join(TMP, "installed")
    _fake_udpipe(flag, {"رفتم": "رفتن"})
    a = resolve._lemmas("fa", "رفتم")
    _analyzer_installed(flag)
    return a, resolve._lemmas("fa", "رفتم"), ["رفتن"]


# ---------------------------------------------------------------- the sentence model installed while it runs
def _model_case(mod, fn, arg):
    import glossmodel
    real = glossmodel.sentence
    there = [False]
    glossmodel.sentence = lambda code, say=None, cancel=None: ("a model of " + code) if there[0] else None
    try:
        m = __import__(mod)
        a = getattr(m, fn)(arg)
        there[0] = True                     # installed from Settings: glossmodel.sentence answers now
        if CONTROL:
            empty_all()
            getattr(m, "_MODEL", {}).clear()
        return a, getattr(m, fn)(arg), "a model of " + arg
    finally:
        glossmodel.sentence = real


@case
def glossscore_NEAR():
    return _model_case("glossscore", "_near_model", "fa")


@case
def glosstranslate_MODEL():
    return _model_case("glosstranslate", "_open_model", "fa")


@case
def glosstranslate_MODEL_KEY():
    import glossmodel
    import glosstranslate
    real = glossmodel.sentence
    glossmodel.sentence = lambda code, say=None, cancel=None: ("a model of " + code) if code == "fa" else None
    try:
        a = glosstranslate._open_model("fa")
        return a, glosstranslate._open_model("ar"), None      # no model knows Arabic here
    finally:
        glossmodel.sentence = real


def _drive(case_name, control):
    """Run one case in this process: prints RESULT <case> before=.. after=.. expected=.. -> SEES | STALE."""
    global CONTROL, TMP, lookup, languages
    CONTROL = control
    sys.path.insert(0, LIB)
    TMP = tempfile.mkdtemp(prefix="cachedrive-")
    import lookup as _lookup
    import languages as _languages
    lookup, languages = _lookup, _languages
    lookup.DICT_DIR = os.path.join(TMP, "dict")
    os.makedirs(lookup.DICT_DIR)
    try:
        before, after, expected = CASES[case_name]()
        b, a, e = norm(before), norm(after), norm(expected)
        print("RESULT %s before=%r after=%r expected=%r -> %s" % (case_name, b, a, e, "SEES" if a == e else "STALE"))
    except Exception as ex:          # noqa: BLE001
        import traceback
        tb = traceback.extract_tb(ex.__traceback__)[-1]
        print("RESULT %s ERROR %s: %s @ %s:%d" % (case_name, type(ex).__name__, ex, os.path.basename(tb.filename),
                                                   tb.lineno))
    finally:
        import shutil
        shutil.rmtree(TMP, ignore_errors=True)


def _run(case_name, control):
    env = dict(os.environ, CACHEDRIVE_CONTROL="1" if control else "0")
    p = subprocess.run([sys.executable, os.path.abspath(__file__), "--drive", case_name], env=env,
                       capture_output=True, text=True, timeout=600)
    lines = [ln for ln in p.stdout.splitlines() if ln.startswith("RESULT ")]
    return lines[-1] if lines else "no RESULT line; exit %d; stderr: %s" % (p.returncode, p.stderr[-2000:])


class CachesSeeAChangedFile(unittest.TestCase):
    pass


def _make(case_name, control):
    def test(self):
        line = _run(case_name, control)
        self.assertTrue(line.endswith("-> SEES"), line)
    test.__doc__ = "%s: %s" % (case_name, "a fresh read gives the expectation" if control
                               else "the second read sees the changed file")
    return test


for _name in CASES:
    setattr(CachesSeeAChangedFile, "test_" + _name, _make(_name, False))
    if _name != "glosstranslate_MODEL_KEY":                 # a key fault: nothing to empty, no fresh twin
        setattr(CachesSeeAChangedFile, "test_" + _name + "_fresh", _make(_name, True))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--drive"]:
        _drive(sys.argv[2], os.environ.get("CACHEDRIVE_CONTROL") == "1")
    else:
        unittest.main()
