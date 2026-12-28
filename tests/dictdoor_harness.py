#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The Dictionary door's harness (a0.8.7, lib/dictdoor.py, docs/dictionary.md).

    python3 tests/dictdoor_harness.py fixture <dict dir> [--bilingual]   small dictionaries, fa and it (and their bilingual)
    python3 tests/dictdoor_harness.py serve <tmp> <port> [<dict dir>]   (DD_STAND_IN=it: Italian read by StandIn)
                                        the real serve.main in a temporary tree (tests/cardkit_harness.py serve_it),
                                        its dict/ the given folder's files linked in (read only); the door's kept
                                        store is the tree's (root/dictionary), never the checkout's

The fixture is written by owndict's own Writer, so it is a file of the real form: Persian دست with two senses, an
example, a synonym, an idiom (دست از پا درازتر) under it, رفتن with its past form رفتم, a redirect; Italian casa
with its plural case, and a form whose lemma has no entry (andavo -> andare), as the built Italian file has
246,451 of (12-25).
"""
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
for folder in ("markdown/exlex", "markdown/app", "youtube/lib", "lib", "tests", "."):
    sys.path.insert(0, str(REPO / folder))

import json                                     # noqa: E402
import shutil                                   # noqa: E402
import writtensource                            # noqa: E402

# THE FIXTURES' COMPUTER SHIPS NO WRITTEN DATABASE (data/written, lib/writtensource.py) unless a test lays one
# (written_fixture; DD_WRITTEN for serve): the door's sections are the fixture's dictionaries, as each test names them.
# A folder that never exists: no file is read, none can be made there.
writtensource.SHIPPED = os.path.join(os.devnull, "written")

WRITTEN_COLS = ["head", "kind", "parts", "pos", "form_of", "meanings", "when", "own_sense", "proof", "tag", "teach",
                "example", "rank", "batch"]
WRITTEN_ROWS = [
    {"head": "دست", "kind": "word", "parts": "دست", "pos": "NOUN", "meanings": "hand ; side (of a game)",
     "example": json.dumps({"id": "covost:xpair:7", "text": "دستت را بده.", "trans": "Give me your hand."},
                           ensure_ascii=False)},
    {"head": "دست زدن", "kind": "compound-verb", "parts": "دست زدن", "pos": "VERB", "meanings": "to touch ; to clap",
     "when": "followed by به"},
]


def written_fixture(d):
    """A Persian written database of two rows in `d` (with the shipped record, data/written/source.json), and
    writtensource.SHIPPED pointed at it."""
    os.makedirs(d, exist_ok=True)
    shutil.copy(str(REPO / "data" / "written" / "source.json"), d)
    with open(os.path.join(d, "fa-en.written.tsv"), "w", encoding="utf-8") as f:
        f.write("\t".join(WRITTEN_COLS) + "\n")
        for r in WRITTEN_ROWS:
            f.write("\t".join(r.get(c, "") for c in WRITTEN_COLS) + "\n")
    writtensource.SHIPPED = d


def _meta(key, name, rules=None):
    """The meta a real build writes (lib/owndict.py build): the source as lib/languages.json declares it."""
    import owndict
    code, x = owndict.declared(key)
    cr = x.get("credit") or {}
    return {"name": name, "source": cr.get("by", ""), "licence": cr.get("licence", ""), "url": x.get("url") or "",
            "revision": x.get("revision") or "", "sha256": "0" * 64, "built": "2026-12-25",
            "rules": str(owndict.OWN_RULES if rules is None else rules), "language": code, "format": x.get("format")}


def fixture(d):
    import owndict
    d = Path(d)
    d.mkdir(parents=True, exist_ok=True)
    fa = d / "fa.own.wiktionary.db"
    if fa.exists():
        fa.unlink()
    w = owndict.Writer(str(fa), "fa")
    w.add({"word": "دست", "pos": "noun", "sound": "دَست", "page": "دست",
           "senses": [{"gloss": "بخش انتهایی هر یک از دو عضو بالاتنه انسان.", "labels": ["جانوری"],
                       "examples": [{"text": "دستش را بلند کرد.", "ref": "سعدی"}], "syn": ["کف"]},
                      {"gloss": "یک دور از بازی.", "labels": ["عامیانه"]}],
           "related": [("idiom", "دست از پا درازتر")]})
    w.add({"word": "دست از پا درازتر", "kind": "idiom", "page": "دست از پا درازتر",
           "senses": [{"gloss": "ناکام و ناامید بازگشتن."}]})
    w.add({"word": "رفتن", "pos": "verb", "page": "رفتن", "senses": [{"gloss": "از جایی به جای دیگر شدن."}]})
    w.add({"word": "کتاب", "pos": "noun", "page": "کتاب", "senses": [{"gloss": "نوشته‌ای که صفحه‌های آن به هم دوخته شده است."}]})
    w.form("رفتم", "رفتن", ["past", "first-person"])
    w.redirect("فکر کردن", "رفتن")
    w.close(_meta("fa.wiktionary", "Persian Wiktionary"))
    it = d / "it.own.wiktionary.db"
    if it.exists():
        it.unlink()
    w = owndict.Writer(str(it), "it")
    w.add({"word": "casa", "pos": "noun", "page": "casa",
           "senses": [{"gloss": "Edificio destinato ad abitazione.", "examples": [{"text": "Torno a casa."}]}]})
    w.form("case", "casa", ["plural"])
    w.form("andavo", "andare", ["imperfect"])
    w.close(_meta("it.wiktionary", "Italian Wiktionary"))
    print(d)


def bilingual_fixture(d):
    """The languages' bilingual dictionaries (dict/fa.db, dict/it.db, lookup.create's tables, as lib/getdict.py
    builds them), for the door's bilingual section: Persian شدن and ساختن, which the own fixture has not (as the
    real fa.own.wiktionary lacks them, 12-26); دست, which both have; آوردن, whose form آوردم only this file lists;
    Italian lungo, which the own fixture has not, and casa, which both have; parte and partire, which share the
    written form parti; Arabic بيت in the language's file and in the Egyptian variety's (dict/ar.egy.db), the
    Levantine one (dict/ar.lev.db) without it."""
    import lookup
    d = Path(d)
    d.mkdir(parents=True, exist_ok=True)
    rows = {"fa": [(1, "شدن", "verb", "to become\nto happen", ["شد", "شدم"],
                    [(1, 0, "خسته شدم.", "I got tired.", "")]),
                   (2, "ساختن", "verb", "to build, to make", ["ساخت"], []),
                   (3, "دست", "noun", "hand", ["دستها"], []),
                   (4, "آوردن", "verb", "to bring", ["آوردم"], [])],
            "it": [(1, "lungo", "adj", "long", ["lunga", "lunghi"], [(1, 0, "Un viaggio lungo.", "A long journey.", "")]),
                   (2, "casa", "noun", "house\nhome", ["case"], []),
                   # one written form, two words: tu parti (partire), le parti (parte) -- the sentence tells them apart
                   (3, "parte", "noun", "part", ["parti"], []),
                   (4, "partire", "verb", "to leave", ["parti", "parto"], [])],
            # Arabic and two of its varieties: بيت in the language's and in the Egyptian, nothing in the Levantine
            "ar": [(1, "بيت", "noun", "house", ["بيوت"], [])],
            "ar.egy": [(1, "بيت", "noun", "house, home (Egyptian)", [], [])],
            "ar.lev": [(1, "كتير", "adv", "a lot", [], [])]}
    for code, entries in rows.items():
        p = d / ("%s.db" % code)
        if p.exists():
            p.unlink()
        c = lookup.create(str(p))
        for eid, head, pos, sense, forms, examples in entries:
            c.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (?,?,?,?)", (eid, head, pos, sense))
            for f in [head] + forms:
                c.execute("INSERT INTO form (form, entry_id) VALUES (?,?)", (f, eid))
            for x in examples:
                c.execute("INSERT INTO example (entry_id, sense, text, trans, ref) VALUES (?,?,?,?,?)", x)
        for k, v in {"licence": "CC BY-SA 4.0", "built": "2026-12-26", "entries": str(len(entries)),
                     "source": "Wiktionary, extracted by kaikki.org (wiktextract)"}.items():
            c.execute("INSERT INTO meta VALUES (?,?)", (k, v))
        c.commit()
        c.close()
    print(d)


class StandIn:
    """A stand-in analyzer on lib/analyzer.py's backend interface, answering by `rules` {form: f(previous word) ->
    (lemma, upos)}; every other word is its own lemma.  tests/test_dictdoor_sentence and tests/dictdoor_sentence.mjs
    read a word in its sentence by it."""
    name = "udpipe"

    def __init__(self, codes, rules):
        self.codes, self.rules = tuple(codes), rules

    def languages(self):
        return self.codes

    def status(self, code):
        return {"package": True, "resource": True, "usable": True, "loaded": True, "version": "stand-in",
                "resource_id": "stand-in", "why": ""}

    def analyze(self, code, text, syntax=False, context=""):
        import analyzer
        spans = analyzer.source_tokens(text)
        tokens = []
        for i, (a, b) in enumerate(spans):
            surface = text[a:b]
            prev = text[spans[i - 1][0]:spans[i - 1][1]] if i else ""
            lemma, upos = self.rules.get(surface.lower(), lambda _p: (surface.lower(), "X"))(prev)
            word = analyzer.Word(id="s0.w%d" % (i + 1), token="t%d" % i, source="udpipe", status=analyzer.CONTEXTUAL,
                                 lemma=lemma, upos=upos, start=a, end=b, surface=surface)
            tokens.append(analyzer.Token(id="t%d" % i, start=a, end=b, surface=surface, sentence="s0", words=(word,)))
        return analyzer.Result(language=code, text=text, outcome=analyzer.OK, backend="udpipe",
                               sentences=(("s0", 0, len(text)),), tokens=tuple(tokens))


# the stand-in's Italian: "parti" is partire after tu, parte after le; "lunghissimo" is lungo only in a sentence (after
# a word), so the word typed alone -- read bare by the door's analyzer way -- does not reach it
# "voi parti": the reading a real analyzer gave "tu parti" (UDPipe, 12-26: parte, a verb), which no entry has
SENTENCE_RULES = {"parti": lambda prev: ("partire", "VERB") if prev.lower() == "tu" else
                  ("parte", "VERB") if prev.lower() == "voi" else ("parte", "NOUN"),
                  "lunghissimo": lambda prev: ("lungo", "ADJ") if prev else ("lunghissimo", "X")}


def serve(tmp, port, dicts=None):
    tmp = Path(tmp)
    for d in ("dict", "config", "root/books", "root/youtube/videos", "library", "exercises", "anki", "tray"):
        (tmp / d).mkdir(parents=True, exist_ok=True)
    if not (tmp / "root" / "lib").exists():     # a page served from the tree climbs to the checkout's lib/
        os.symlink(str(REPO / "lib"), str(tmp / "root" / "lib"))
    if dicts:
        for name in os.listdir(dicts):
            if name.endswith(".db") and not (tmp / "dict" / name).exists():
                os.symlink(os.path.realpath(os.path.join(dicts, name)), str(tmp / "dict" / name))
    if os.environ.get("DD_STAND_IN"):           # Italian read in its sentence by StandIn, and no other analyzer
        import analyzer
        analyzer.reset((StandIn(("it",), SENTENCE_RULES),) if os.environ["DD_STAND_IN"] == "it" else ())
    if os.environ.get("DD_WRITTEN"):            # the Persian written database of two rows (written_fixture)
        written_fixture(str(tmp / "written"))
    import glossreview
    glossreview.STORE = str(tmp / "review")     # the review's folders in the tree, never the checkout's review/
    if os.environ.get("DD_SEED_REVIEW"):        # casa's definition glossed with one chunk Parseh was unsure of
        seed_review(tmp)
    import cardkit_harness
    cardkit_harness.serve_it(tmp, int(port), True, "tray")


def seed_review(tmp):
    """The Italian Wiktionary's casa, its definition glossed into the sentence store (the door's source
    "dictionary:<entry id>") with its second chunk marked doubtful (glossing.doubt_stored's form), so the entry's
    page offers Have an AI assistant review the glosses….  The store is the one cardkit_harness.serve_it points texts at."""
    import dictdoor
    import lookup
    import texts
    import test_glossdoubt
    lookup.DICT_DIR = str(Path(tmp) / "dict")
    texts.STORE = os.path.join(str(tmp), "texts")
    os.makedirs(texts.STORE, exist_ok=True)
    eid = next(g for g in dictdoor.search("it", "casa")["groups"] if g["source"] == "it.wiktionary")["entries"][0]["id"]
    texts.keep_sentence("it", "en", "Edificio destinato ad abitazione.", {
        "chunks": [{"fa": "Edificio", "en": "building"},
                   {"fa": "destinato ad abitazione.", "en": "for a dwelling", "doubt": test_glossdoubt.doubt(silent=True)}],
        "by": "parseh", "made": {"levels": ["dictionary"]}}, "dictionary:%s" % eid)
    texts.keep_sentence("it", "en", "Torno a casa.", {
        # a doubt record is kept for a chunk Parseh was sure of too: no mark on it.  Torno's line is the dictionary's
        # alone, a reason only the review reads: no mark either, and the dialog says it apart
        "chunks": [{"fa": "Torno", "en": "I go back", "doubt": dict(test_glossdoubt.doubt(), spoke="own")}, {"fa": "a casa.", "en": "home", "doubt": test_glossdoubt.doubt()}], "by": "parseh"},
        "dictionary:%s" % eid)


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "fixture":
        fixture(sys.argv[2])
        if "--bilingual" in sys.argv:
            bilingual_fixture(sys.argv[2])
    elif len(sys.argv) >= 4 and sys.argv[1] == "serve":
        serve(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else None)
    else:
        sys.exit(__doc__)
