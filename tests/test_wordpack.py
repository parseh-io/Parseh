# SPDX-License-Identifier: GPL-3.0-or-later
"""What the modules about the Words door's practice pack take from here: a tree of its own for every test (Tree), small
corpora and dictionaries, and a stand-in of the analyzer.  The pack itself (lib/wordpack.py, docs/words.md) is tested by
tests/smart/fn/words-pack.py.

Fixtures of its own, made here in a temporary tree: small corpora in both
shapes (format 1, and format 2 with Tatoeba's numbers and the pivot tables),
small dictionaries (with and without the example and topic tables), an
ARASAAC folder, WordNet's tables and a video on the shelf.  Nothing is
downloaded, and nothing outside the temporary tree is read or written.
"""
import contextlib
import json
import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import books         # noqa: E402
import corpus        # noqa: E402
import getanalysis   # noqa: E402
import getarasaac    # noqa: E402
import getsyn        # noqa: E402
import getsentmodel  # noqa: E402
import lookup        # noqa: E402
import analyzer  # noqa: E402
import wordpack      # noqa: E402
import wordsense     # noqa: E402
import wordstore     # noqa: E402
import writtensource  # noqa: E402
import ytpages       # noqa: E402

FILLER_IT = [
    ("Oggi il tempo è molto bello e caldo.", "Today the weather is very nice and warm."),
    ("Mio fratello lavora in una grande città.", "My brother works in a big city."),
    ("Domani andiamo al mare con gli amici.", "Tomorrow we go to the sea with friends."),
    ("La mia casa è vicina alla stazione centrale.", "My house is near the central station."),
    ("Lei legge un libro ogni sera prima di dormire.", "She reads a book every evening before sleeping."),
    ("Noi mangiamo sempre la pasta a pranzo.", "We always eat pasta at lunch."),
    ("Il treno parte alle otto di mattina.", "The train leaves at eight in the morning."),
    ("Loro hanno comprato una macchina nuova ieri.", "They bought a new car yesterday."),
]
# more, so that a word in a third of one word's translations is plainly rarer
# in the corpus as a whole, as it is in Tatoeba's hundreds of thousands
FILLER_IT += [("%s %s." % (a, b), "%s %s." % (c, d)) for a, c in (
    ("Mio cugino", "My cousin"), ("La ragazza", "The girl"), ("Il vecchio", "The old man"),
    ("Lo studente", "The student")) for b, d in (
    ("legge un libro in giardino", "reads a book in the garden"),
    ("mangia una mela in cucina", "eats an apple in the kitchen"),
    ("guarda la televisione ogni sera", "watches television every evening"),
    ("scrive una lettera alla nonna", "writes a letter to grandma"),
    ("ascolta la musica alla radio", "listens to music on the radio"),
    ("beve un caffè al bar", "drinks a coffee at the bar"))]


def make_corpus(path, code, rows, numbers=False, pivots=(), mid_by=True, solos=None):
    """A corpus as lib/getcorpus.py builds it.  `rows` [(src, dst)] or, with
    `numbers` (format 2), [(src, dst, src_no, dst_no, src_by, dst_by)].
    `pivots` [(src, dst, src_no, dst_no, via, mid, mid_no, routes)] make the
    pivot and ptok tables of docs/words.md; the middle's author is "carla",
    or, `mid_by` False, a pivot table built before it was kept.  `solos`
    (format 3) [(src, no, by, skill)] or dicts with the `solo` table's columns
    (coll, grp, ref, licence, credit, ana) are the sentences nobody
    translated; None makes a corpus of format 2, with no such table."""
    c = corpus.create(path)
    if solos is None:
        c.executescript("DROP TABLE IF EXISTS stok; DROP TABLE IF EXISTS solo; DROP TABLE IF EXISTS coll;")
    for r in solos or ():
        r = r if isinstance(r, dict) else dict(zip(("src", "src_no", "src_by", "skill"), r))
        r = dict({"coll": "tatoeba", "grp": 1, "ref": "solo:%s" % r.get("src_no"), "licence": "CC BY 2.0 FR",
                  "credit": "{}", "ana": "", "src_no": None, "src_by": None, "skill": None}, **r)
        sid = c.execute("INSERT INTO solo (src, coll, grp, ref, src_no, src_by, skill, licence, credit, ana) "
                        "VALUES (?,?,?,?,?,?,?,?,?,?)", tuple(r[k] for k in (
                            "src", "coll", "grp", "ref", "src_no", "src_by", "skill", "licence", "credit",
                            "ana"))).lastrowid
        c.executemany("INSERT INTO stok VALUES (?,?)",
                      [(w, sid) for w in dict.fromkeys(corpus.words_of(code, r["src"]))])
    # corpus.create makes today's format (2: numbers and the pivot tables);
    # a fixture of an older corpus takes away what that one did not have.
    if not numbers:
        for col in ("src_no", "dst_no", "src_by", "dst_by"):
            c.execute("ALTER TABLE pair DROP COLUMN %s" % col)
    if not pivots:
        c.executescript("DROP TABLE IF EXISTS ptok; DROP TABLE IF EXISTS pivot;")
    elif not mid_by:
        c.execute("ALTER TABLE pivot DROP COLUMN mid_by")
    df = {}
    for r in rows:
        if numbers:
            pid = c.execute("INSERT INTO pair (src, dst, src_no, dst_no, src_by, dst_by) "
                            "VALUES (?,?,?,?,?,?)", r).lastrowid
        else:
            pid = c.execute("INSERT INTO pair (src, dst) VALUES (?,?)", r[:2]).lastrowid
        words = corpus.words_of(code, r[0])
        c.executemany("INSERT INTO tok (word, pair_id) VALUES (?,?)", [(w, pid) for w in words])
        for w in words:
            df[w] = df.get(w, 0) + 1
    c.executemany("INSERT INTO df (word, n) VALUES (?,?)", sorted(df.items()))
    if pivots:
        for src, dst, sno, dno, via, mid, mno, routes in pivots:
            pid = c.execute("INSERT INTO pivot (src, dst, src_no, dst_no, src_by, dst_by, via, "
                            "mid, mid_no, routes) VALUES (?,?,?,?,?,?,?,?,?,?)",
                            (src, dst, sno, dno, "ann", "bob", via, mid, mno, routes)).lastrowid
            if mid_by:
                c.execute("UPDATE pivot SET mid_by = 'carla' WHERE id = ?", (pid,))
            c.executemany("INSERT INTO ptok VALUES (?,?)",
                          [(w, pid) for w in corpus.words_of(code, src)])
    c.executemany("INSERT INTO meta (key, value) VALUES (?,?)",
                  [("pairs", str(len(rows))), ("built", "2026-12-01"), ("source", "a fixture")])
    c.commit()
    c.close()


def make_dict(path, entries, examples=None, topics=None, meta=None):
    """A dictionary as lib/getdict.py builds it: entries [(id, headword, pos,
    senses (one per line), [forms])]; `examples` [(entry_id, sense, text,
    trans, ref)] and `topics` [(entry_id, sense, topic)] make the a0.8.0
    tables, absent otherwise."""
    c = lookup.create(path)
    # lookup.create makes a0.8.0's example and topic tables; an older
    # dictionary (examples/topics None) had neither.
    if examples is None:
        c.execute("DROP TABLE IF EXISTS example")
    if topics is None:
        c.execute("DROP TABLE IF EXISTS topic")
    for eid, head, pos, sense, forms in entries:
        c.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (?,?,?,?)",
                  (eid, head, pos, sense))
        for f in [head] + list(forms):
            c.execute("INSERT INTO form (form, entry_id) VALUES (?,?)", (f, eid))
    if examples is not None:
        c.executemany("INSERT INTO example VALUES (?,?,?,?,?)", examples)
    if topics is not None:
        c.executemany("INSERT INTO topic VALUES (?,?,?)", topics)
    for k, v in dict({"licence": "CC BY-SA 4.0", "built": "2026-11-30"}, **(meta or {})).items():
        c.execute("INSERT INTO meta VALUES (?,?)", (k, v))
    c.commit()
    c.close()


# the meanings as a0.8.2's sorter kept them (fixes.md 1 holds the new rules: tests/test_words_fixes_build.py)
OLD_SORTER = patch.multiple(wordsense, RULE_SORT_HIGHLIGHT=False, RULE_SORT_DICTIONARY_ONLY=False,
                            RULE_SORT_NOT_COMMON=False)


class Tree(unittest.TestCase):
    """A temporary Parseh tree every module is pointed at, with NO ANALYZER AND NO SENTENCE MODEL in it, whatever the
    computer running the tests has installed: the analyzer's backends are none (analyzer.reset(()), put back after the
    test), the analyzers' folder (lib/getanalysis.py FOLDER, through which the Arabic vocaliser is reached) and the
    sentence model's folder (lib/getsentmodel.py FOLDER) are the tree's own, empty.  A test that wants
    either brings its own stand-in (FakeAnalyzer, wordpack.build's sentence_model).  Without this, on a computer with
    the analyzer installed every build of this module took the analyzer's path, and with the sentence model installed
    the second of two builds kept the first's links and scores (NoAnalyzer's meta: "links": 44, "links_kept": 0
    against "links": 0, "links_kept": 44)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="parseh-wordpack-")
        self.addCleanup(self.tmp.cleanup)        # even when setUp or tearDown fails part-way
        t = self.tmp.name
        self.dirs = {k: os.path.join(t, k) for k in ("corpus", "dict", "arasaac", "mt", "books", "videos", "words",
                                                           "written")}
        for d in self.dirs.values():
            os.makedirs(d)
        self.patches = [patch.object(corpus, "CORPUS_DIR", self.dirs["corpus"]),
                        patch.object(wordpack, "CORPUS_DIR", self.dirs["corpus"]),
                        patch.object(lookup, "DICT_DIR", self.dirs["dict"]),
                        patch.object(getarasaac, "ARASAAC_DIR", self.dirs["arasaac"]),
                        patch.object(getsyn, "MT_DIR", self.dirs["mt"]),
                        patch.object(books, "BOOKS_DIR", self.dirs["books"]),
                        patch.object(ytpages, "VIDEOS", self.dirs["videos"]),
                        # the build reads the pair's choice of books and videos (a0.8.3): this tree's, never the checkout's
                        patch.object(wordstore, "WORDS_DIR", self.dirs["words"]),
                        # no sentence model, whatever is installed beside the checkout: an absent folder
                        patch.object(getsentmodel, "FOLDER", os.path.join(t, "sentmodel")),
                        # the analyzers' folder too: the Arabic vocaliser (lib/glosssound.py _vocalise) is reached
                        # through it, not through analyzer's backends, and where it is installed it read every word
                        # of test_an_arabic_pack_differs_only_by_the_analyzer_s_readings' "without" build
                        patch.object(getanalysis, "FOLDER", os.path.join(t, "analysis")),
                        # the written database (lib/writtensource.py, a0.8.7): the tree's own folder, empty unless a
                        # test writes a file there; the shipped files would otherwise be read by every Persian build
                        patch.object(writtensource, "SHIPPED", self.dirs["written"])]
        for p in self.patches:
            p.start()
        self.analyzer_before = (dict(analyzer._BACKENDS), analyzer._defaults_loaded)
        self.analyzer_put_back_after()
        analyzer.reset(())              # no analyzer, whatever is installed beside the checkout

    def analyzer_put_back_after(self):
        """The analyzer's backends as they are now, put back when the test ends: a later test in this
        process that expects the default backends finds them (reset() alone would leave none, and the
        defaults marked as loaded)."""
        was = (dict(analyzer._BACKENDS), analyzer._defaults_loaded)

        def put_back():
            with analyzer._LOCK:
                analyzer._BACKENDS.clear()
                analyzer._BACKENDS.update(was[0])
                analyzer._defaults_loaded = was[1]
            analyzer.clear_cache()
        self.addCleanup(put_back)

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def corpus(self, code, gloss, rows, **kw):
        make_corpus(corpus.path_for(code, gloss), code, rows, **kw)

    def dictionary(self, code, entries, **kw):
        make_dict(lookup.path_for(code), entries, **kw)

    def build(self, code="it", gloss="en", **kw):
        wordpack.build(code, gloss, say=lambda *_a: None, **kw)
        c = wordpack.open(code, gloss)
        self.addCleanup(c.close)
        return c

    def joined(self, code="it", gloss="en", chunks=None, build=True, **kw):
        """The pack (built, unless told not to) with the books and videos of the shelf read beside it (lib/wordown.py), as
        every reader of a pack has it.  `chunks`: one made book's [(place, src, dst, first)], in place of the shelf."""
        import wordown
        if build:
            self.build(code, gloss, **kw)
        one = {"kind": "book", "name": "b", "title": "A book", "lang": code, "gloss": gloss, "folder": self.dirs["books"]}
        with contextlib.ExitStack() as made:
            if chunks is not None:
                made.enter_context(patch.object(wordpack, "shelf_titles", lambda *_a, **_k: iter([dict(one)])))
                made.enter_context(patch.object(wordpack, "shelf_read", lambda _t: list(chunks)))
            wordown.refresh(code, gloss)
        c = wordstore._open_pack(code, gloss)
        c.row_factory = sqlite3.Row
        self.addCleanup(c.close)
        if getattr(c, "own", None):
            self.assertEqual(c.execute("SELECT topic, why FROM own.title WHERE why != ''").fetchall(), [])
        return c

    def sents(self, c, key):
        return [dict(r) for r in c.execute("SELECT * FROM sent WHERE key = ? ORDER BY id", (key,))]


PIANO_PLAN = [
    ("Il nostro piano per domani è molto semplice.", "Our plan for tomorrow is very simple."),
    ("Lui ha un piano segreto per la festa.", "He has a secret plan for the party."),
    ("Questo piano non funzionerà mai, credimi.", "This plan will never work, believe me."),
    ("Abbiamo bisogno di un piano migliore adesso.", "We need a better plan now."),
]
PIANO_FLOOR = [
    ("Abito al terzo piano di questo palazzo.", "I live on the third floor of this building."),
    ("Il suo ufficio è al primo piano, vero?", "His office is on the first floor, right?"),
    ("Siamo saliti fino all'ultimo piano a piedi.", "We climbed to the top floor on foot."),
    ("Il bagno è al piano di sopra, a destra.", "The bathroom is on the upper floor, on the right."),
]


ITALIAN_DICT = [
    (1, "cane", "noun", "dog, male dog\nhammer", ["cani"]),
    (2, "essere", "verb", "Used as a copula. to be\nto exist", ["sono", "è", "era"]),
    (3, "Tom", "name", "Tom (a name)", []),
    (4, "piano", "noun", "plan, project\nfloor, storey\npiano", ["piani"]),
    (5, "dare via", "verb", "to give away", ["diede via"]),
    (6, "dare", "verb", "to give", ["do", "dà", "diede"]),
    (7, "via", "adv", "away, off", []),
    (8, "sonare", "verb", "obsolete form of suonare", ["sono"]),
]
CANE = [
    ("Il cane di Tom dorme sempre sul divano.", "Tom's dog always sleeps on the sofa."),
    ("I cani del vicino abbaiano tutta la notte.", "The neighbour's dogs bark all night."),
    ("Mio padre porta il cane al parco ogni giorno.", "My father takes the dog to the park every day."),
    ("Tom è un uomo molto gentile con tutti.", "Tom is a very kind man to everyone."),
    ("Tom ha dato via tutti i suoi vecchi libri.", "Tom gave away all his old books."),
    ("Lei ha dato via la sua bicicletta rossa ieri.", "She gave away her red bicycle yesterday."),
    ("Mio nonno diede via la sua casa al mare.", "My grandfather gave away his house by the sea."),
    ("Io sono molto stanco dopo il lavoro di oggi.", "I am very tired after today's work."),
]


class FakeAnalyzer:
    """A stand-in analyzer (lib/analyzer.py's backend interface) that answers by rules {form: f(prev) ->
    (lemma, upos)}, prev the word before; every other word is its own lemma."""
    name = "udpipe"

    def __init__(self, codes, rules):
        self.codes, self.rules = tuple(codes), rules

    def languages(self):
        return self.codes

    def status(self, code):
        return {"package": True, "resource": True, "usable": True, "loaded": True, "version": "fake",
                "resource_id": "fake", "why": ""}

    def analyze(self, code, text, syntax=False, context=""):
        spans = analyzer.source_tokens(text)
        tokens = []
        for i, (a, b) in enumerate(spans):
            surface = text[a:b]
            prev = text[spans[i - 1][0]:spans[i - 1][1]] if i else ""
            lemma, upos = self.rules.get(surface.lower(), lambda _p: (surface.lower(), "X"))(prev)
            word = analyzer.Word(id="s0.w%d" % (i + 1), token="t%d" % i, source="udpipe",
                                 status=analyzer.CONTEXTUAL, lemma=lemma, upos=upos, start=a, end=b,
                                 surface=surface)
            tokens.append(analyzer.Token(id="t%d" % i, start=a, end=b, surface=surface, sentence="s0",
                                         words=(word,)))
        return analyzer.Result(language=code, text=text, outcome=analyzer.OK, backend="udpipe",
                               sentences=(("s0", 0, len(text)),), tokens=tuple(tokens))


FA = [
    ("من می‌خواهم امروز به خانه بروم.", "I want to go home today."),
    ("او می‌خواهم را نمی‌گوید و فقط می‌خندد.", "He does not say it and only laughs."),
    ("ما فردا صبح زود به مدرسه می‌رویم.", "We go to school early tomorrow morning."),
    ("کتاب‌ها روی میز بزرگ اتاق هستند.", "The books are on the big table of the room."),
    ("این کتاب برای من خیلی جالب است.", "This book is very interesting for me."),
    ("دیروز در کتابخانه یک کتاب خوب خواندم.", "Yesterday I read a good book in the library."),
]


def add_tables(path, rows):
    """Translation-table rows [(entry_id, line, heading, sense, lang, word)] into a dictionary
    made by make_dict (lookup.create makes the table; folded as written, these words have no marks)."""
    c = sqlite3.connect(path)
    c.executemany("INSERT INTO translation (entry_id, line, heading, sense, lang, word, folded) "
                  "VALUES (?,?,?,?,?,?,?)", [r + (r[5].lower(),) for r in rows])
    c.commit()
    c.close()


APART = [("من هر روز در خانه کار می کنم.", "I work at home every day."),
         ("من این کار را با دقت می کنم.", "I do this work carefully."),
         ("من همیشه به حرف تو گوش می کنم.", "I always listen to what you say."),
         ("شاعر از می ناب و ساقی گفت.", "The poet spoke of pure wine and the cupbearer."),
         ("کتاب ها روی میز بزرگ اتاق هستند.", "The books are on the big table of the room."),
         ("من کتاب ها را دیروز به او دادم.", "I gave him the books yesterday."),
         ("آن کتاب ها خیلی قدیمی و گران هستند.", "Those books are very old and expensive.")]
FA_DICT = [(1, "پدر", "noun", "father", []),
           (2, "کردن", "verb", "to do", ["کرد", "کنم"]),
           (3, "کرد", "noun", "Kurd", []),
           (4, "مار", "noun", "snake", []),
           (5, "می", "noun", "wine", []),
           (6, "ناب", "adj", "pure", []),
           (7, "کتاب", "noun", "book", []),
           (8, "کار", "noun", "work", [])]


# SENTENCES NOBODY TRANSLATED (lane D, the improvements' 5.2)
SOLO_DICT = [
    (1, "il", "article", "the", ["la", "lo", "le"]), (2, "essere", "verb", "to be", ["è", "sono"]),
    (3, "forno", "noun", "oven", ["forni"]), (4, "nonna", "noun", "grandmother", []),
    (5, "vecchio", "adj", "old", ["vecchia", "vecchie"]), (6, "molto", "adv", "very", []),
    (7, "caldo", "adj", "hot", ["calda"]), (8, "adesso", "adv", "now", []),
    (9, "mettere", "verb", "to put", ["metto"]), (10, "torta", "noun", "cake", []),
    (11, "nel", "prep", "in the", []), (12, "della", "prep", "of the", ["del"]),
    (13, "e", "conj", "and", []), (14, "pronto", "adj", "ready", ["pronta"]),
    (15, "questo", "pron", "this", ["questa"]), (16, "non", "adv", "not", []),
    (17, "funzionare", "verb", "to work", ["funziona"]), (18, "riva", "noun", "shore\nbank", []),
    (19, "fiume", "noun", "river", []), (20, "bello", "adj", "beautiful", ["bella"]),
    (21, "chiesa", "noun", "church", ["chiese"]), (22, "chiedere", "verb", "to ask", ["chiese"]),
    (23, "cane", "noun", "dog", ["cani"]), (24, "grande", "adj", "big", []),
    (25, "sulla", "prep", "on the", []), (26, "Roma", "name", "Rome", []),
]
SOLO_PAIRS = [
    ("Il forno è molto caldo adesso.", "The oven is very hot now."),
    ("La riva del fiume è bella.", "The bank of the river is beautiful."),
    ("La chiesa è vecchia e bella.", "The church is old and beautiful."),
    ("Le chiese di Roma sono belle.", "The churches of Rome are beautiful."),
    ("Il gatto è nel giardino adesso.", "The cat is in the garden now."),
    ("Il cane è vecchio e molto bello.", "The dog is old and very beautiful."),
    ("Il cane della nonna è grande.", "Grandmother's dog is big."),
    ("Questo cane non è molto grande.", "This dog is not very big."),
    ("La nonna è molto vecchia adesso.", "Grandmother is very old now."),
    ("La torta è pronta adesso.", "The cake is ready now."),
    ("Questa torta è molto bella.", "This cake is very beautiful."),
] + FILLER_IT
SOLOS = [
    ("Il forno della nonna è vecchio.", 7001, "lucia", 5),
    ("Metto la torta nel forno adesso.", 7002, "marco", 3),
    ("Il forno è caldo e la torta è pronta.", 7003, "", None),
    ("Questo forno sgangherato non funziona.", 7004, "ann", 5),         # a word the pack does not know
    ("Il forno!", 7005, "ann", 5),                                                            # too short
    ("Il forno della nonna è molto vecchio.", 7006, "ann", 3),                      # a near-duplicate
    ("La nonna è sulla riva del fiume adesso.", 7007, "lucia", 5),
    ("Le chiese sono molto vecchie.", 7008, "lucia", 5),
    ("Il cane della nonna è vecchio.", 7009, "lucia", 5),            # cane has three translated already
]


class Solo(Tree):
    """Sentences a person wrote that nobody translated (source 5): read only for a word short of three,
    held to the rules of any sentence, a native speaker's preferred, and sorted by the sense rule."""

    def tearDown(self):
        wordpack.TRACE = None
        super().tearDown()

    def build_solo(self, solos=SOLOS, **kw):
        import collections
        self.corpus("it", "en", SOLO_PAIRS, numbers=False, solos=solos)
        self.dictionary("it", SOLO_DICT)
        wordpack.TRACE = collections.defaultdict(collections.Counter)
        with patch.object(wordpack, "GRAMMAR_RANK", 0):
            return self.build(**kw)
