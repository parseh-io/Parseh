# SPDX-License-Identifier: GPL-3.0-or-later
"""THE GLOSSING SEES A FILE THAT CHANGED UNDER IT.  A person installs a dictionary again, fetches a frequency list or the synonyms
anew, installs the analyzer or the sentence model, and Parseh goes on running: each function that remembers what it read is
asked, the file is changed as that action changes it -- a whole new one put in its place -- and it is asked again.  Both
answers are held: the first is the first file's, the second the second's."""
import collections
import json
import os
import sqlite3
from unittest import mock

import analyzer
import corpus
import getsyn
import glossagree
import glossback
import glossendings
import glossforms
import glossing
import glosslexicon
import glossline
import glossmodel
import glossphrase
import glossscore
import glosssense
import glosstranslate
import languages
import lookup
import pivotrank
import resolve
from fn import test


def plain(x):
    if isinstance(x, dict):
        return {k: plain(v) for k, v in sorted(x.items())}
    if isinstance(x, (set, frozenset)):
        return sorted(plain(v) for v in x)
    return [plain(v) for v in x] if isinstance(x, (list, tuple, sqlite3.Row)) else x


def put(path, write):
    """A whole new file, made aside and put in the old one's place, as every installer of Parseh does."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    write(path + ".part")
    os.replace(path + ".part", path)


def text(path, s):
    with open(path, "w", encoding="utf-8") as f:
        f.write(s)


def install(code, entries, translations=()):
    """dict/<code>.db of [(headword, part of speech, meaning, tags, [(form, what it is)])], and [(entry, meaning, language, word)]."""
    def write(path):
        c = sqlite3.connect(path)
        c.executescript(lookup.SCHEMA)
        c.executemany("INSERT INTO meta VALUES (?,?)", [("format", str(lookup.DB_FORMAT)), ("language", code)])
        for i, (head, pos, sense, tags, forms) in enumerate(entries, 1):
            c.execute("INSERT INTO entry (id, headword, pos, sense, sense_tags) VALUES (?,?,?,?,?)", (i, head, pos, sense, tags))
            c.executemany("INSERT INTO form (form, entry_id, note) VALUES (?,?,?)", [(f, i, note) for f, note in forms])
        c.executemany("INSERT INTO translation (entry_id, line, heading, sense, lang, word, folded) VALUES (?,0,0,?,?,?,?)", [(e, s, g, w, w) for e, s, g, w in translations])
        c.commit()
        c.close()
    put(lookup.path_for(code), write)


HOUSE, GO = ("house", "noun", "a building", "", []), ("go", "verb", "to move", "", [("went", "past")])
CASA, BUILDING = ("casa", "noun", "house", "", []), "a building"
of = languages.get_or_default
# what remembers: (the language, the first dictionary, the second), the question, its two answers; a dictionary as (entries, translations)
DICTIONARIES = {
    "the spellings of Hindi with a dot": ("hi", [("घर", "noun", "house", "", [])], [("घर", "noun", "house", "", []), ("ज़रा", "adv", "a little", "", [])],
                                          lambda: lookup._nuqta_spellings(of("hi")), {}, {"जरा": ["ज़रा"]}),
    "the spellings of Arabic with vowels": ("ar", [("بيت", "noun", "house", "", [])], [("بيت", "noun", "house", "", []), ("كَتَبَ", "verb", "to write", "", [])],
                                            lambda: lookup._marked_spellings(of("ar"), "[\u064b-\u0652]"), {}, {"كتب": ["كَتَبَ"]}),
    "an entry's forms": ("it", [("cane", "noun", "dog", "", [("cani", "plural")])], [("casa", "noun", "house", "", [("case", "plural")])],
                         lambda: glossforms._rows("it", 1), [["cani", "plural"]], [["case", "plural"]]),
    "a word's forms": ("it", [("casa", "noun", "house", "", [("case", "plural")])], [("casa", "noun", "house", "", [("case", "plural"), ("casette", "diminutive plural")])],
                       lambda: glossforms._formset("it", "casa", "noun"), ["case"], ["case", "casette"]),
    "the words that have a meaning": ("it", [("urlare", "verb", "to shout", "", [])], [("gridare", "verb", "to shout", "", [])],
                                      lambda: glossforms._own_senses("it"), {"shout": ["urlare"]}, {"shout": ["gridare"]}),
    "the Persian words with a half-space": ("fa", [("خانه", "noun", "house", "", [])], [("خانه", "noun", "house", "", []), ("می\u200cخواهم", "verb", "I want", "", [])],
                                            lambda: glossforms._fa_zwnj_headword("میخواهم"), None, "می\u200cخواهم"),
    "a verb's past": ("en", [("go", "verb", "to move", "", [])], [GO], lambda: glossing._form("en", "go", "verb", {"past"}), "go", "went"),
    "a word's variants": ("it", [("dire", "verb", "to say", "", [("dico", "first-person singular present")])],
                          [("dire", "verb", "to say", "", [("dico", "first-person singular present"), ("dissi", "first-person singular past historic")])],
                          lambda: glossing._variants("it", "dire"), ["dico", "dire"], ["dico", "dire", "dissi"]),
    "whether a word is vulgar": ("en", [("blast", "noun", "explosion", "", [])], [("blast", "noun", "damn", "vulgar", [])], lambda: glossing._vulgar("en", "blast"), False, True),
    "the Italian adjective of a form": ("it", [CASA], [("bello", "adj", "beautiful", "", [("belle", "feminine plural")])], lambda: glossing._it_adjective("belle"), "belle", "bello"),
    "the words a form can be of": ("en", [HOUSE], [HOUSE, GO], lambda: glossing._lemmas_of("en", "went"), ["went"], ["go", "went"]),
    "the Italian verb of a form": ("it", [CASA], [("dire", "verb", "to say", "", [("dissi", "first-person singular past historic")])], lambda: glossphrase._it_lemma("dissi"), "dissi", "dire"),
    "the English word of a form": ("en", [HOUSE], [GO], lambda: glosssense._en_heads("went"), [], ["go"]),
    "the Persian verbs by their present": ("fa", [("خواندن", "verb", "to read", "", [])], [("خواندن", "verb", "to read", "", [("خوان", "present stem")])],
                                           lambda: glossendings._fa_two_way(of("fa"), "میخواند", "خواندن"), None, "3sg"),
    "whether a word is a name": ("it", [("Roma", "noun", "a city", "", [])], [("Roma", "name", "Rome", "", [])], lambda: glossline._a_name("Roma", "it"), False, True),
    "a dictionary read backwards": ("it", [CASA], [CASA, ("cane", "noun", "dog", "", [])], lambda: sorted(glossback.index("it")), ["house"], ["dog", "house"]),
    "the English entries between two languages": ("en", [HOUSE], [("go", "verb", "to move", "", [])], lambda: pivotrank._en_entries("go"), [], [[1, "verb", [""]]]),
    "the English translations between two languages": ("en", ([HOUSE], [(1, BUILDING, "it", "casa")]), ([HOUSE], [(1, BUILDING, "it", "magione")]),
                                                       lambda: pivotrank._tables("house", "it"), [[1, 0, "noun", 0, BUILDING, "casa", ""]], [[1, 0, "noun", 0, BUILDING, "magione", ""]]),
    "the English words counted together": ("en", [HOUSE], [GO], lambda: pivotrank._fold(collections.Counter({"went": 1})), {"went": 1}, {"go": 1, "went": 1}),
    "the English rows of the lexicon": ("en", ([HOUSE], [(1, BUILDING, "it", "casa")]), ([HOUSE], [(1, BUILDING, "it", "magione")]),
                                        lambda: glosslexicon._en_rows("house", "it"), [[1, 0, BUILDING, "casa"]], [[1, 0, BUILDING, "magione"]]),
}


def twice(t, what, first, ask, second, was, now):
    first()
    t.eq(plain(ask()), was, what + ": as the first says")
    second()
    t.eq(plain(ask()), now, what + ": as the new one says")


@test("caches: a dictionary installed again")
def _(t):
    for n, (what, (code, one, two, ask, was, now)) in enumerate(DICTIONARIES.items()):
        put_in = lambda d, code=code: install(code, *(d if isinstance(d, tuple) else (d,)))
        with mock.patch.object(lookup, "DICT_DIR", str(t.tmp / str(n) / "dict")):
            twice(t, what, lambda: put_in(one), ask, lambda: put_in(two), was, now)


@test("caches: the frequency list and the synonyms fetched again")
def _(t):
    freq = str(t.tmp / "corpus" / "it.freq.txt")
    with mock.patch.object(corpus, "CORPUS_DIR", str(t.tmp / "corpus")):
        twice(t, "how common a word is", lambda: put(freq, lambda p: text(p, "casa 10\ncane 5\n")), lambda: glossing._rank("it", "cane"), lambda: put(freq, lambda p: text(p, "cane 10\ncasa 5\n")), 2, 1)
    for n, (what, ask, was, now) in enumerate([("a word's synonyms", lambda: glosssense._syn("big"), [], ["larg"]), ("all the synonyms", glossagree._syn_table, {}, {"big": ["larg"]})]):
        with mock.patch.object(getsyn, "MT_DIR", str(t.tmp / str(n))):
            table = lambda words, n=n: put(str(t.tmp / str(n) / "synonyms.en.json"), lambda p: text(p, json.dumps({"stem": getsyn.STEM_RULES, "synonyms": words})))
            twice(t, what, lambda: table({}), ask, lambda: table({"big": ["larg"]}), was, now)


@test("caches: the analyzer installed")
def _(t):
    here = []

    class Program:
        name = "udpipe"

        def languages(self):
            return ("fa",)

        def status(self, _code):
            return dict(dict.fromkeys(("package", "resource", "usable", "loaded"), bool(here)), version="made up", resource_id="made up", why="")

        def analyze(self, code, s, syntax=False, context=""):
            tokens = []
            for i, (a, b) in enumerate(analyzer.source_tokens(s)):
                w = analyzer.Word(id="s0.w%d" % (i + 1), token="t%d" % i, source="udpipe", status=analyzer.CONTEXTUAL, lemma={"رفتم": "رفتن"}.get(s[a:b], s[a:b]), upos="VERB", start=a, end=b, surface=s[a:b])
                tokens.append(analyzer.Token(id="t%d" % i, start=a, end=b, surface=s[a:b], sentence="s0", words=(w,)))
            return analyzer.Result(language=code, text=s, outcome=analyzer.OK, backend="udpipe", sentences=(("s0", 0, len(s)),), tokens=tuple(tokens))

    def arrives():
        here.append(1)
        analyzer.clear_cache()                       # the end of every install (lib/getanalysis.py _work)
    try:
        twice(t, "the word that a form is of", lambda: analyzer.reset([Program()]), lambda: resolve._lemmas("fa", "رفتم"), arrives, [], ["رفتن"])
    finally:
        analyzer.reset()


@test("caches: the sentence model installed")
def _(t):
    for what, ask in (("which meaning is near", glossscore._near_model), ("which word answers which", glosstranslate._open_model)):
        here = []
        with mock.patch.object(glossmodel, "sentence", lambda code, **_k: "a model of " + code if here else None):
            twice(t, what, lambda: None, lambda: ask("fa"), lambda: here.append(1), None, "a model of fa")
    with mock.patch.object(glossmodel, "sentence", lambda code, **_k: "a model of fa" if code == "fa" else None):
        t.eq([glosstranslate._open_model("fa"), glosstranslate._open_model("ar")], ["a model of fa", None], "the model of one language is not another's")
