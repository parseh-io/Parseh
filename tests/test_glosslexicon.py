#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The compiled lexicon's shape (lib/glosslexicon.py) is the contract's (docs/glossing.md "The compiled lexicon").

    python3 -m unittest discover -s tests -p test_glosslexicon.py

The schema is created in a temporary file, and every table and column the contract names is in it, and no other.
Standard library only.
"""
import os
import re
import sqlite3
import sys
import shutil
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import glosslexicon as LX     # noqa: E402


def contract_tables():
    """{table: [column, ...]} from the contract's sql block of the lexicon."""
    with open(os.path.join(ROOT, "docs", "glossing.md"), encoding="utf-8") as f:
        doc = f.read()
    part = doc[doc.index("## The compiled lexicon"):]
    sql = part[part.index("```sql") + 6:part.index("```", part.index("```sql") + 6)]
    out = {}
    for m in re.finditer(r"^(\w+)\s*\(([^)]*)\)", sql, re.M):
        out[m.group(1)] = [c.split()[0] for c in m.group(2).split(",")]
    return out


class Schema(unittest.TestCase):
    def test_a_collection_word_that_is_a_headword_stays_itself(self):
        # dict, 2026-12-23: lookup.headwords also lists entries that merely name the word as a form (name -> "nyem",
        # come -> "cum", good -> "better"); a word that is itself a headword of the part of speech stays as it is,
        # and only a form that is not one goes to its lemma (pulled -> pull)
        import lookup
        keep = lookup.headwords
        self.addCleanup(setattr, lookup, "headwords", keep)
        table = {"name": [{"headword": "nyem", "pos": "noun"}, {"headword": "name", "pos": "noun"}],
                 "pulled": [{"headword": "pull", "pos": "verb"}]}
        lookup.headwords = lambda lang, w: table.get(w, [])
        self.assertEqual(LX._corpus_lemma("en", "name", {"noun"}), "name")
        self.assertEqual(LX._corpus_lemma("en", "pulled", {"verb"}), "pull")
        # came -> cum and come, cum listed first (آمدن's 3,560 sentences went to "cum", the vocabulary line said it):
        # among a form's lemmas the one the word's senses already hold is taken
        table["came"] = [{"headword": "came", "pos": "noun"}, {"headword": "cum", "pos": "verb"},
                         {"headword": "come", "pos": "verb"}]
        self.assertEqual(LX._corpus_lemma("en", "came", {"verb"}, held=lambda t: t == "come"), "come")
        self.assertEqual(LX._corpus_lemma("en", "came", {"verb"}, held=lambda t: False), "cum")
        # the whole rule (coordinator, 2026-12-23), one for every pair: 1. the word or a lemma of it the unit's own
        # senses already hold; 2. else the source's part of speech (the word itself first); 3. else the word where it
        # is a headword; 4. else the first lemma
        table.update({"these": [{"headword": "this", "pos": "det"}, {"headword": "this", "pos": "pron"}],
                      "better": [{"headword": "better", "pos": "adj"}, {"headword": "good", "pos": "adj"},
                                 {"headword": "better", "pos": "verb"}],
                      "waited": [{"headword": "waited", "pos": "adj"}, {"headword": "wait", "pos": "verb"}],
                      "Männer": [{"headword": "Mann", "pos": "noun"}]})
        self.assertEqual(LX._corpus_lemma("en", "these", {"pron"}, held=lambda t: t == "these"), "these")
        self.assertEqual(LX._corpus_lemma("en", "these", {"pron"}, held=lambda t: False), "this")
        self.assertEqual(LX._corpus_lemma("en", "waited", {"verb"}, held=lambda t: False), "wait")
        self.assertEqual(LX._corpus_lemma("en", "waited", {"noun"}, held=lambda t: False), "waited")
        self.assertEqual(LX._corpus_lemma("en", "better", {"adj"}, held=lambda t: False), "better")
        self.assertEqual(LX._corpus_lemma("en", "better", {"adj"}, held=lambda t: t == "good"), "good")
        self.assertEqual(LX._corpus_lemma("de", "Männer", {"noun"}, held=lambda t: False), "Mann")
        self.assertEqual(LX._corpus_lemma("en", "name", {"noun"}, held=lambda t: False), "name")

    def test_a_translation_that_failed_is_asked_again(self):
        # stepZ, 2026-12-23: a sentence whose translation failed once was kept as '' and never asked again (a cold
        # run gave the whole sentence, the warm one nothing): no empty answer is kept, and an empty row is asked again
        import glosstranslate
        import translators
        keep_dir, keep_tr = LX.LEXICON_DIR, translators.translate
        self.addCleanup(setattr, translators, "translate", keep_tr)
        self.addCleanup(setattr, LX, "LEXICON_DIR", keep_dir)
        LX.LEXICON_DIR = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, LX.LEXICON_DIR, True)
        said = []

        def fake(provider, a, gloss, part):
            said.append(list(part))
            if len(said) == 1:
                raise RuntimeError("the translator stopped")
            return ["He came." for _ in part]
        translators.translate = fake
        self.assertEqual(glosstranslate.translate("fa", "en", ["او آمد."], provider="nllb"), [""])
        self.assertEqual(glosstranslate.translate("fa", "en", ["او آمد."], provider="nllb"), ["He came."])
        self.assertEqual(len(said), 2)
        self.assertEqual(glosstranslate.translate("fa", "en", ["او آمد."], provider="nllb"), ["He came."])
        self.assertEqual(len(said), 2, "a translation kept is not asked again")

    def test_the_schema_is_the_contracts(self):
        with tempfile.TemporaryDirectory() as td:
            c = sqlite3.connect(os.path.join(td, "fa-en.db"))
            c.executescript(LX.SCHEMA)
            have = {t: [r[1] for r in c.execute("PRAGMA table_info(%s)" % t)]
                    for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            c.close()
        self.assertEqual(have, contract_tables())

    def test_the_stamp_moves_with_the_compile_code_itself(self):
        # the coordinator, 12-25: a grown lexicon kept heads compiled by older code under an unchanged rules=27 (en-fa
        # «he»: نر, نَام on noun senses today's code compiles empty). The stamp reads the compile code, so no number
        # needs remembering: glosslexicon.py and every lib module it imports
        import tempfile, shutil
        from unittest import mock
        d = tempfile.mkdtemp()
        try:
            for f in os.listdir(LX.CODE_DIR):
                if f.endswith(".py"):
                    shutil.copy(os.path.join(LX.CODE_DIR, f), d)
            with mock.patch.object(LX, "CODE_DIR", d):
                LX._code_digest.cache_clear()
                before = LX.sources_stamp("fa", "en")
                self.assertIn("code=", before)
                read = LX.compile_code()
                for m in ("glosslexicon.py", "glossline.py", "lookup.py", "owndict.py", "glossunits.py"):
                    self.assertIn(m, read)
                for m in ("glossline.py", "glosslexicon.py"):
                    with open(os.path.join(d, m), "a") as f:
                        f.write("\n_A_CHANGE = 1\n")
                    LX._code_digest.cache_clear()
                    after = LX.sources_stamp("fa", "en")
                    self.assertNotEqual(before, after, m)
                    before = after
                other = next(f for f in sorted(os.listdir(d)) if f.endswith(".py") and f not in read)
                with open(os.path.join(d, other), "a") as f:              # a module the compile never imports
                    f.write("\n_A_CHANGE = 1\n")
                LX._code_digest.cache_clear()
                self.assertEqual(LX.sources_stamp("fa", "en"), before, other)
        finally:
            shutil.rmtree(d)
            LX._code_digest.cache_clear()

    def test_a_comment_or_a_docstring_moves_no_stamp(self):
        # dictdoor, 12-26: a comment in lib/written.py's head (442d5903) changed the digest, and every sentence of
        # the Texts store was offered "Gloss again: the dictionaries changed". The digest reads the code, not its words
        import tempfile, shutil
        from unittest import mock
        d = tempfile.mkdtemp()
        try:
            for f in os.listdir(LX.CODE_DIR):
                if f.endswith(".py"):
                    shutil.copy(os.path.join(LX.CODE_DIR, f), d)
            with mock.patch.object(LX, "CODE_DIR", d):
                LX._code_digest.cache_clear()
                before = LX.sources_stamp("fa", "en")
                p = os.path.join(d, "written.py")
                with open(p, encoding="utf-8") as f:
                    text = f.read()
                self.assertIn("written.py", LX.compile_code())
                head = text.index('"""', text.index('"""') + 3)
                with open(p, "w", encoding="utf-8") as f:     # a word in the module's docstring, a comment, a blank
                    f.write(text[:head] + " One more word." + text[head:] + "\n# a comment\n\n")
                LX._code_digest.cache_clear()
                self.assertEqual(LX.sources_stamp("fa", "en"), before)
        finally:
            shutil.rmtree(d)
            LX._code_digest.cache_clear()

    def test_a_head_by_its_text_and_a_senses_neighbours_are_read_by_an_index(self):
        # dict, 2026-12-24 (CORE-ORDER 26): "SELECT compiled, kind FROM head WHERE text = ?" (once per word compiled)
        # and "... FROM neighbour WHERE sense_id = ?" (once per sense read) scanned the whole table, which grows with
        # every word glossed. A file opened, new or made before, reads both through an index: its plan says so, and
        # on 40,000 heads it is many times faster than the same question forced to scan (NOT INDEXED)
        keep = LX.LEXICON_DIR
        self.addCleanup(setattr, LX, "LEXICON_DIR", keep)
        self.addCleanup(LX.close_all)
        for made_before in (False, True):
            LX.close_all()
            LX.LEXICON_DIR = tempfile.mkdtemp()
            self.addCleanup(shutil.rmtree, LX.LEXICON_DIR, True)
            if made_before:             # a file of before the index: the schema without it
                c = sqlite3.connect(LX.path_for("fa", "en"))
                c.executescript(LX.SCHEMA.replace("CREATE INDEX IF NOT EXISTS head_text_ix", "-- ")
                                .replace("CREATE INDEX IF NOT EXISTS neighbour_sense_ix", "-- "))
                c.execute("DROP INDEX IF EXISTS head_text_ix")
                c.execute("DROP INDEX IF EXISTS neighbour_sense_ix")
                c.executemany("INSERT INTO meta VALUES (?, ?)", [("format", str(LX.LEXICON_FORMAT)),
                                                                ("language", "fa"), ("gloss", "en")])
                c.commit()
                c.close()
            c = LX._open("fa", "en")
            c.executemany("INSERT INTO head (text, folded) VALUES (?, ?)",
                          [("w%d" % i, "w%d" % i) for i in range(40000)])
            c.executemany("INSERT INTO neighbour (sense_id, folded, count) VALUES (?, ?, 1)",
                          [(i // 2, "n%d" % i) for i in range(80000)])
            c.commit()
            for q in ("SELECT compiled, kind FROM head WHERE text = ?", "SELECT id FROM head WHERE text = ?",
                      "SELECT folded, count FROM neighbour WHERE sense_id = ?"):
                plan = " ".join(r[3] for r in c.execute("EXPLAIN QUERY PLAN " + q, ("w1",)))
                self.assertNotIn("SCAN", plan, (made_before, q))
            asks = ["w%d" % (i * 79) for i in range(400)]

            def took(q):
                t = time.perf_counter()
                got = [c.execute(q, (x,)).fetchone()[0] for x in asks]
                return time.perf_counter() - t, got
            fast, a = took("SELECT kind FROM head WHERE text = ?")
            slow, b = took("SELECT kind FROM head NOT INDEXED WHERE text = ?")
            self.assertEqual(a, b, "the same answers")
            self.assertLess(fast * 5, slow, (made_before, fast, slow))

    def test_a_file_per_language_variety_and_learner(self):
        self.assertEqual(os.path.basename(LX.path_for("fa", "it")), "fa-it.db")
        self.assertEqual(os.path.basename(LX.path_for("ar.egy", "en")), "ar.egy-en.db")

    def test_trust_is_the_briefs_order(self):
        self.assertEqual(sorted(LX.TRUST, key=LX.TRUST.get),
                         ["human", "corpus", "en-tables", "bilingual", "definition", "roundtrip", "model", "written"])



# --- compiling, on small dictionaries made here --------------------------------------------------------------------
import json                   # noqa: E402
import time                   # noqa: E402
from unittest import mock     # noqa: E402
import corpus                 # noqa: E402
import lookup                 # noqa: E402
import owndict                # noqa: E402
import wordpack               # noqa: E402

PACK = """
CREATE TABLE trans (key TEXT, trans TEXT, shown TEXT, n INTEGER, dict_sense INTEGER, split INTEGER DEFAULT 0);
CREATE TABLE meaning (key TEXT, trans TEXT, entry INTEGER, line INTEGER, via TEXT DEFAULT '', unit TEXT DEFAULT '',
                      kind TEXT DEFAULT '');
CREATE TABLE sent (id INTEGER PRIMARY KEY, key TEXT, trans TEXT, src TEXT, at INTEGER, len INTEGER);
"""


class Compile(unittest.TestCase):
    """شیر is lion, faucet and milk; the sources that say so, each rung of the order of trust."""

    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.d = os.path.join(td.name, "dict")
        self.cor = os.path.join(td.name, "corpus")
        os.makedirs(self.d)
        os.makedirs(self.cor)
        for p in (mock.patch.object(lookup, "DICT_DIR", self.d), mock.patch.object(corpus, "CORPUS_DIR", self.cor),
                  mock.patch.object(wordpack, "CORPUS_DIR", self.cor),
                  mock.patch.object(LX, "LEXICON_DIR", os.path.join(td.name, "lexicon"))):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(LX.close_all)
        self.addCleanup(LX._EN_CACHE.clear)
        self.bilingual()
        self.english()

    def db(self, name, schema):
        c = sqlite3.connect(os.path.join(self.d if not name.endswith(".words.db") else self.cor, name))
        c.executescript(schema)
        return c

    def bilingual(self, milk="milk"):
        p = os.path.join(self.d, "fa.db")
        if os.path.exists(p):
            os.unlink(p)
        c = self.db("fa.db", lookup.SCHEMA)
        c.execute("INSERT INTO entry (id, headword, pos, sense, sense_tags) VALUES (1, 'شیر', 'noun', ?, '\n\n')",
                  ("lion\nfaucet, tap\n" + milk,))
        c.execute("INSERT INTO entry (id, headword, pos, sense, sense_tags) VALUES (2, 'دسته', 'noun', 'handle', '')")
        c.execute("INSERT INTO entry (id, headword, pos, sense, sense_tags) VALUES (3, 'الان', 'adv', "
                  "'unhamzated form of الآن', '')")
        c.executemany("INSERT INTO form (form, entry_id) VALUES (?, ?)", [("شیر", 1), ("دسته", 2), ("الان", 3)])
        c.commit()
        c.close()

    def english(self):
        c = self.db("en.db", lookup.SCHEMA)
        c.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (10, 'lion', 'noun', 'big cat')")
        c.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (11, 'milk', 'noun', 'white liquid')")
        c.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (12, 'handle', 'noun', 'part held')")
        rows = [(10, 0, 0, "big cat", "fa", "شیر", "شیر"), (10, 0, 0, "big cat", "it", "leone", "leone"),
                (11, 0, 0, "white liquid", "fa", "شیر", "شیر"), (11, 0, 0, "white liquid", "it", "latte", "latte"),
                (12, 0, 0, "part held", "it", "manico", "manico")]
        c.executemany("INSERT INTO translation (entry_id, line, heading, sense, lang, word, folded) "
                      "VALUES (?, ?, ?, ?, ?, ?, ?)", rows)
        c.commit()
        c.close()

    def pack(self):
        c = self.db("fa-en.words.db", PACK)
        c.execute("INSERT INTO trans VALUES ('شیر', 'lion', 'lion', 15, 0, 0)")
        c.execute("INSERT INTO meaning VALUES ('شیر', 'lion', 1, 0, '', '', 'gloss')")
        c.executemany("INSERT INTO sent (key, trans, src, at, len) VALUES ('شیر', 'lion', ?, ?, 3)",
                      [("شیر جنگل غرید", 0), ("آن شیر جنگل", 3)])
        c.commit()
        c.close()

    def own(self):
        c = self.db("fa.own.wiktionary.db", owndict.SCHEMA)
        c.execute("INSERT INTO entry (id, word, folded, pos, kind) VALUES (1, 'شیر', 'شیر', 'noun', 'word')")
        c.execute("INSERT INTO sense (id, entry_id, n, gloss) VALUES (1, 1, 0, 'جانوری درنده از تیره گربه‌سانان')")
        c.execute("INSERT INTO sense (id, entry_id, n, gloss) VALUES (2, 1, 1, 'دسته.')")
        c.commit()
        c.close()

    def by(self, ss, origin, line):
        return next(s for s in ss if s["origin"] == origin and s["line"] == line)

    def eq(self, s):
        return [(e["text"], e["trust"], sorted({p["kind"] for p in e["proof"]})) for e in s["equivalents"]]

    def test_the_bilingual_senses_and_the_english_tables(self):
        ss = LX.senses("fa", "en", "شیر")
        self.assertEqual(self.eq(self.by(ss, "bilingual", 0)), [("lion", 3, ["bilingual", "en-tables"])])
        self.assertEqual(self.eq(self.by(ss, "bilingual", 1)), [("faucet", 4, ["bilingual"]), ("tap", 4, ["bilingual"])])
        self.assertEqual(self.eq(self.by(ss, "bilingual", 2)), [("milk", 3, ["bilingual", "en-tables"])])

    def test_a_source_whose_licence_forbids_derivatives_gives_the_lexicon_nothing(self):
        # zh.moe (CC BY-ND 3.0 TW, the coordinator 2026-12-25): an own source marked "derive": false is quoted whole
        # by the Dictionary door and gives the engine nothing: no candidate sense, no equivalent from its
        # definition's words, nothing stored; a free own source beside it still comes through
        self.own()
        c = self.db("fa.own.second.db", owndict.SCHEMA)
        c.execute("INSERT INTO entry (id, word, folded, pos, kind) VALUES (1, 'شیر', 'شیر', 'noun', 'word')")
        c.execute("INSERT INTO sense (id, entry_id, n, gloss) VALUES (1, 1, 0, 'دسته.')")
        c.commit()
        c.close()
        rec = [{"key": "wiktionary", "name": "w", "format": "kaikki", "derive": False},
               {"key": "second", "name": "s", "format": "kaikki"}]
        with mock.patch.object(owndict, "_declared", lambda code: [dict(x) for x in rec] if code == "fa" else []):
            ss = LX.senses("fa", "en", "شیر")
        own = [s for s in ss if s["origin"] == "own"]
        self.assertTrue(own, "the free source's sense comes through")
        self.assertEqual({s["entry"].split(":")[0] for s in own}, {"fa.second"}, [s["entry"] for s in own])
        self.assertNotIn("جانوری درنده از تیره گربه‌سانان", [s["definition"] for s in ss])

    def test_a_written_entry_fills_an_absence_only(self):
        # dict's trial (2026-12-23): an entry an LLM wrote once is read only where no source gives the unit English,
        # as its own source class "written" below every other; off, nothing changes (the stamp neither)
        import written
        wd = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, wd, True)
        self.addCleanup(setattr, written, "DIR", written.DIR)
        self.addCleanup(setattr, written, "WRITTEN_ENTRIES", written.WRITTEN_ENTRIES)
        with open(os.path.join(wd, "fa-en.written.tsv"), "w", encoding="utf-8") as fh:
            fh.write("head\tpos\tmeanings\ttag\tclass\tagreement\n")
            fh.write("دست کردن\tverb\tto put one's hand in ; to reach into\t\tb\tsame first\n")
            fh.write("شیر\tnoun\tbrave man\t\ta\tsame first\n")
        written.DIR, written.WRITTEN_ENTRIES = wd, False
        off = LX.sources_stamp("fa", "en")
        self.assertEqual([s for s in LX.senses("fa", "en", "دست کردن") if s["equivalents"]], [])
        written.WRITTEN_ENTRIES = True
        self.assertNotEqual(LX.sources_stamp("fa", "en"), off, "the written file joins the stamp when on")
        ss = LX.senses("fa", "en", "دست کردن")
        self.assertEqual([(s["origin"], self.eq(s)) for s in ss],
                         [("written", [("to put one's hand in", 8, ["written"]), ("to reach into", 8, ["written"])])])
        self.assertNotIn("brave man", [e["text"] for s in LX.senses("fa", "en", "شیر") for e in s["equivalents"]],
                         "a head a source gives English is never filled")
        written.WRITTEN_ENTRIES = False
        self.assertEqual(LX.sources_stamp("fa", "en"), off)

    def test_a_written_sense_beside_sourced_ones_behind_its_own_switch(self):
        # the written-senses database (a0.8.7, the coordinator 12-24): what the pilot found missing is mostly a SENSE of
        # a word the stores know, so a written sense may stand BESIDE sourced ones, behind written.BESIDE_SOURCES (off,
        # WRITTEN_ENTRIES its master): trust 8, proof "written" with its check, `when` as gov, the tag as labels, last;
        # where `own_sense` names an own sense the word holds, its meanings go to that sense
        import json
        import written
        self.own()
        wd = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, wd, True)
        for k in ("DIR", "WRITTEN_ENTRIES", "BESIDE_SOURCES"):
            self.addCleanup(setattr, written, k, getattr(written, k, False))
        proof = {"ref": "written:w-model:fa-b01", "check": "kept", "checker": "c-model"}
        cols = ("head", "kind", "parts", "pos", "form_of", "meanings", "when", "own_sense", "proof", "tag", "teach",
                "example", "rank", "batch")
        rows = [("شیر", "word", "", "noun", "", "brave man ; hero", "of a person", "", json.dumps(proof), "literary",
                 "brave man", json.dumps({"id": "x:pair:1", "text": "او شیر است", "trans": "He is a hero"}), "3",
                 "fa-b01"),
                ("شیر", "word", "", "noun", "", "big cat", "", "fa.own.wiktionary:1:0",
                 json.dumps(dict(proof, check="mended", ref="written:w-model:fa-b02")), "", "big cat", "", "3", "fa-b02")]
        with open(os.path.join(wd, "fa-en.written.tsv"), "w", encoding="utf-8") as fh:
            fh.write("".join("\t".join(r) + "\n" for r in [cols] + rows))
        written.DIR, written.WRITTEN_ENTRIES, written.BESIDE_SOURCES = wd, False, False
        strip = lambda x: [dict(s, id=0, head_id=0, equivalents=[dict(e, id=0, sense_id=0) for e in s["equivalents"]])
                           for s in x]
        plain = LX.senses("fa", "en", "شیر")
        off = LX.sources_stamp("fa", "en")
        written.WRITTEN_ENTRIES = True
        absent = LX.sources_stamp("fa", "en")
        self.assertEqual(strip(LX.senses("fa", "en", "شیر")), strip(plain), "off: a head a source gives English is never filled")
        written.BESIDE_SOURCES = True
        on = LX.sources_stamp("fa", "en")
        self.assertEqual(len({off, absent, on}), 3, "each setting its own stamp")
        self.assertIn("fa-en.written.tsv", on)
        ss = LX.senses("fa", "en", "شیر")
        self.assertEqual([s["origin"] for s in ss], [s["origin"] for s in plain] + ["written"], "last, a sense more")
        w = ss[-1]
        self.assertEqual((w["entry"], w["gov"], w["labels"], w["examples"]),
                         ("fa-en:fa-b01", "of a person", "literary", ["او شیر است"]))
        self.assertEqual(self.eq(w), [("brave man", 8, ["written"]), ("hero", 8, ["written"])])
        self.assertEqual(w["equivalents"][0]["proof"][0]["ref"], "written:w-model:fa-b01 kept")
        own0 = self.by(ss, "own", 0)
        self.assertEqual(self.eq(own0), [("big cat", 8, ["written"])], "the own sense it renders holds it")
        self.assertEqual(own0["equivalents"][0]["proof"][0]["ref"], "written:w-model:fa-b02 mended:c-model")
        self.assertEqual(strip([s for s in ss if s["origin"] not in ("own", "written")]),
                         strip([s for s in plain if s["origin"] != "own"]), "every sourced sense as it was")
        written.WRITTEN_ENTRIES = False
        self.assertEqual(LX.sources_stamp("fa", "en"), off)
        self.assertEqual(strip(LX.senses("fa", "en", "شیر")), strip(plain))

    def test_the_table_heads_join_the_stamp_only_when_on(self):
        # dict's tableheads (8e1d3775): its list of multiword heads changes the units, so a compiled lexicon is redone
        # when it changes; off, the stamp is as it was
        import tableheads
        from unittest import mock
        with mock.patch.object(tableheads, "stamp", return_value=""):     # off (on by default for fa since 1307dfde)
            off = LX.sources_stamp("fa", "en")
        self.assertNotIn("tableheads", off)
        with mock.patch.object(tableheads, "stamp", return_value="rules=1;fa=9:9"):
            self.assertIn("tableheads=rules=1;fa=9:9", LX.sources_stamp("fa", "en"))
        with mock.patch.object(tableheads, "stamp", return_value=""):
            self.assertEqual(LX.sources_stamp("fa", "en"), off)

    def test_a_learner_of_italian_through_the_english_senses(self):
        ss = LX.senses("fa", "it", "شیر")
        self.assertEqual(self.eq(self.by(ss, "bilingual", 0)), [("leone", 3, ["bilingual", "en-tables"])])
        self.assertEqual(self.eq(self.by(ss, "bilingual", 2)), [("latte", 3, ["bilingual", "en-tables"])])
        self.assertEqual(self.eq(self.by(ss, "bilingual", 1)), [], "no English table says faucet in Italian")

    def test_human_translations_come_first_with_their_neighbours(self):
        self.pack()
        ss = LX.senses("fa", "en", "شیر")
        lion = self.by(ss, "bilingual", 0)
        self.assertEqual(self.eq(lion), [("lion", 1, ["bilingual", "en-tables", "human"])])
        self.assertEqual((lion["seen"], lion["share"]), (15, 1.0))
        self.assertEqual(lion["neighbours"], {"جنگل": 2, "غرید": 1})

    def test_a_pack_only_meaning_goes_behind_its_senses_dictionary_meanings(self):
        # fa-en 142 چاشت "morning": the pack's own pair ranked above the dictionary's "brunch", "morning meal" of
        # the same sense; a pack pair that is a dictionary meaning still confirms and reorders (lion)
        self.pack()
        c = sqlite3.connect(os.path.join(self.cor, "fa-en.words.db"))
        c.execute("INSERT INTO trans VALUES ('شیر', 'spigot', 'spigot', 4, 0, 0)")
        c.execute("INSERT INTO meaning VALUES ('شیر', 'spigot', 1, 1, '', '', 'gloss')")
        c.commit()
        c.close()
        ss = LX.senses("fa", "en", "شیر")
        self.assertEqual([e["text"] for e in self.by(ss, "bilingual", 1)["equivalents"]], ["faucet", "tap", "spigot"])
        self.assertEqual(self.eq(self.by(ss, "bilingual", 0))[0][0], "lion")
        on = LX.sources_stamp("fa", "en")       # a word compiled under one setting is compiled again under the other
        try:
            LX.PACK_BEHIND = False
            self.assertNotEqual(LX.sources_stamp("fa", "en"), on)
        finally:
            LX.PACK_BEHIND = True

    def test_the_own_dictionary_senses_by_their_definitions_words(self):
        self.own()
        ss = LX.senses("fa", "en", "شیر")
        own = [s for s in ss if s["origin"] == "own"]
        self.assertEqual([s["definition"] for s in own], ["جانوری درنده از تیره گربه‌سانان", "دسته."])
        self.assertEqual(self.eq(own[0]), [], "a definition in sentences gives no equivalent")
        self.assertEqual(self.eq(own[1]), [("handle", 5, ["definition"])])
        ss = LX.senses("fa", "it", "شیر")
        # the sense by its definition (a pair through English is ranked by pivotrank: the sense with an equivalent first)
        self.assertEqual(self.eq([s for s in ss if s["origin"] == "own" and s["definition"] == "دسته."][0]),
                         [("manico", 5, ["definition"])])

    def test_pivotrank_is_a_switch_off_by_default(self):
        # step 4b2: pivotrank's order made written fa-it glosses worse (readers 11.5 to 4); wired, off until mended.
        # A word compiled under one setting is compiled again under the other (the stamp says which)
        self.assertFalse(LX.PIVOTRANK)
        off = LX.sources_stamp("fa", "it")
        try:
            LX.PIVOTRANK = True
            self.assertNotEqual(LX.sources_stamp("fa", "it"), off)
        finally:
            LX.PIVOTRANK = False

    def test_the_line_is_read_by_glossline(self):
        # lane dict's reader: a line pointing to its parts is no sense, an explanation keeps its text and gives
        # nothing, a letter's name nothing, a list opened by "to" keeps it
        c = sqlite3.connect(os.path.join(self.d, "fa.db"))
        c.execute("INSERT INTO entry (id, headword, pos, sense, sense_tags) VALUES (4, 'زندگی‌کردن', 'verb', ?, '\n\n')",
                  ("used other than figuratively or idiomatically: see live, in.\n"
                   "God, seen as self-sufficient and existing by himself\nto rely on, trust, or expect",))
        c.execute("INSERT INTO entry (id, headword, pos, sense, sense_tags) VALUES (5, 'کاف', 'noun', "
                  "'name of the letter K, k', '')")
        c.executemany("INSERT INTO form (form, entry_id) VALUES (?, ?)", [("زندگی‌کردن", 4), ("کاف", 5)])
        c.commit()
        c.close()
        ss = [s for s in LX.senses("fa", "en", "زندگی‌کردن") if s["origin"] == "bilingual"]
        self.assertEqual([s["definition"] for s in ss],
                         ["God, seen as self-sufficient and existing by himself", "to rely on, trust, or expect"])
        self.assertEqual(self.eq(ss[0]), [])
        self.assertEqual([e[0] for e in self.eq(ss[1])], ["to rely on", "to trust", "to expect"])
        self.assertEqual([self.eq(s) for s in LX.senses("fa", "en", "کاف")], [[]])

    def test_a_form_of_another_word_is_no_meaning(self):
        self.assertEqual([self.eq(s) for s in LX.senses("fa", "en", "الان")], [[]])

    def test_compiled_again_when_a_source_changes(self):
        self.assertEqual(self.by(LX.senses("fa", "en", "شیر"), "bilingual", 2)["definition"], "milk")
        self.assertEqual(LX.compile_words("fa", "en", ["شیر"]), 0, "kept: nothing changed")
        time.sleep(0.01)
        self.bilingual(milk="milk, dairy")
        lookup._CONNS.map = {}
        self.assertEqual(LX.compile_words("fa", "en", ["شیر"]), 1)
        self.assertEqual(self.eq(self.by(LX.senses("fa", "en", "شیر"), "bilingual", 2)),
                         [("milk", 3, ["bilingual", "en-tables"]), ("dairy", 4, ["bilingual"])])

    def test_the_earning_questions_cross_the_frequency_bands(self):
        # lane models: the questions came in id order, the commonest words first (their first sense right 60-73 %), so
        # a pick was never earned; they are drawn across the bands, one question a word, the same draw each time
        c = self.db("fa-en.words.db", PACK)
        rows = [("c%d" % k, "a") for k in range(5) for _ in range(40)] + [("r%d" % k, "a") for k in range(10)]
        c.executemany("INSERT INTO sent (key, trans, src, at, len) VALUES (?, ?, 'x y', 0, 1)", rows)
        c.commit()
        c.close()
        two = lambda code, gloss, key, **k: [{"equivalents": [{"text": "a"}], "definition": ""},
                                             {"equivalents": [{"text": key + "b"}], "definition": ""}]
        with mock.patch.object(LX, "senses", two):
            got = LX.earning_items("fa", "en", 10)
            again = LX.earning_items("fa", "en", 10)
        keys = [g["options"][1]["equivalent"][:-1] for g in got]
        self.assertEqual(len(got), 10)
        self.assertEqual(len(set(keys)), 10)                       # one question a word
        self.assertGreaterEqual(sum(k.startswith("r") for k in keys), 3)    # the rare band asked too
        self.assertEqual(got, again)

    def test_an_english_dictionary_rebuilt_under_the_process_is_read_again(self):
        # units' f490f5da found its caches keyed by language, never by the file; the English rows and the genders
        # read from en.db are the same class here: rows added to en.db while the process runs are seen at once
        self.assertEqual(LX._en_rows("trust", "it"), [])
        self.assertIsNone(LX.gender("it", "fiducia"))
        c = sqlite3.connect(os.path.join(lookup.DICT_DIR, "en.db"))
        c.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (30, 'trust', 'noun', 'confidence')")
        c.execute("INSERT INTO translation (entry_id, line, heading, sense, lang, word, folded, tags) "
                  "VALUES (30, 0, 0, 'confidence', 'it', 'fiducia', 'fiducia', 'feminine')")
        c.commit()
        c.close()
        os.utime(os.path.join(lookup.DICT_DIR, "en.db"), ns=(1, 1))      # a rebuilt file: another stamp
        self.assertEqual([r[3] for r in LX._en_rows("trust", "it")], ["fiducia"])
        self.assertEqual(LX.gender("it", "fiducia"), "f")

    def test_a_verb_pivots_through_the_verbs_tables(self):
        # "to trust" goes into Italian by trust's verb rows (fidarsi), never the noun's (fiducia)
        c = sqlite3.connect(os.path.join(lookup.DICT_DIR, "en.db"))
        c.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (20, 'trust', 'noun', 'confidence')")
        c.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (21, 'trust', 'verb', 'to place confidence in')")
        c.executemany("INSERT INTO translation (entry_id, line, heading, sense, lang, word, folded) "
                      "VALUES (?, ?, ?, ?, ?, ?, ?)",
                      [(20, 0, 0, "confidence", "it", "fiducia", "fiducia"),
                       (21, 0, 0, "to place confidence in", "it", "fidarsi", "fidarsi")])
        c.commit()
        c.close()
        LX._EN_CACHE.clear()
        self.assertEqual(LX._pivot("to trust", "it"), ["fidarsi"])
        self.assertEqual(LX._pivot("trust", "it"), ["fiducia"])

    def test_the_pair_s_sentences_a_rung_below_human_translations(self):
        # dict's L2: the meanings the collection's aligned sentences earned for a lemma (glosscorpus.details) are an
        # equivalent of origin "corpus", trusted below a pack's human meanings and above the English tables; one not
        # earned gives nothing; the file's stamp is in the sources' stamp
        import glosscorpus
        got = {"equivalents": [{"text": "lion", "count": 40, "share": 0.6, "earned": 1},
                               {"text": "king of beasts", "count": 9, "share": 0.1, "earned": 1},
                               {"text": "roar", "count": 3, "share": 0.05, "earned": 0}]}
        with mock.patch.object(glosscorpus, "details", return_value=got), \
                mock.patch.object(glosscorpus, "path_for", return_value=os.path.join(self.d, "fa-en.corpus.db")):
            self.assertIn("corpus=", LX.sources_stamp("fa", "en"))
            ss = LX.senses("fa", "en", "شیر")
        lion = [e for s in ss for e in s["equivalents"] if e["text"] == "lion"][0]
        self.assertEqual(lion["trust"], LX.TRUST["corpus"])
        self.assertIn("corpus", {p["kind"] for p in lion["proof"]})
        new = [s for s in ss if s["origin"] == "corpus"]
        self.assertEqual([[e["text"] for e in s["equivalents"]] for s in new], [["king of beasts"]])
        self.assertNotIn("roar", [e["text"] for s in ss for e in s["equivalents"]])

    def test_an_english_headword_s_own_translation_rows(self):
        # English as the source (en -> it): the headword's own translation table is read, a row under the sense whose
        # definition shares its label's words (bilingual rung), a row the dump could not place (line -1) kept as the
        # entry's equivalent, one rung lower; never only the definitions' words (container -> contenitore)
        c = sqlite3.connect(os.path.join(lookup.DICT_DIR, "en.db"))
        c.executemany("INSERT INTO entry (id, headword, pos, sense) VALUES (?, ?, ?, ?)",
                      [(50, "house", "noun", "A structure built as a dwelling.\nA theatre."),
                       (51, "dwelling", "noun", "a home"), (52, "theatre", "noun", "a playhouse")])
        c.executemany("INSERT INTO translation (entry_id, line, heading, sense, lang, word, folded) "
                      "VALUES (?, ?, ?, ?, ?, ?, ?)",
                      [(50, -1, 0, "human abode", "it", "casa", "casa"),
                       (50, 4, 1, "theatre", "it", "teatro", "teatro"),
                       (51, 0, 0, "a home", "it", "abitazione", "abitazione")])
        c.commit()
        c.close()
        LX._EN_CACHE.clear()
        ss = LX.senses("en", "it", "house")
        eqs = {e["text"]: e for s in ss for e in s["equivalents"]}
        self.assertIn("casa", eqs)
        self.assertIn("teatro", eqs)
        theatre = [s for s in ss if "teatro" in [e["text"] for e in s["equivalents"]]][0]
        self.assertEqual(theatre["definition"], "A theatre.")
        self.assertLess(eqs["teatro"]["trust"], eqs["casa"]["trust"])

    def test_the_corpus_equivalent_by_its_lemma(self):
        # step 2, measured: the collection's aligned words are forms ("pulled"), and the phrase rules inflected them
        # again ("had pulleded"); a corpus equivalent is the lemma of its part of speech where the gloss language's
        # dictionary names one ("pull" for a verb), else it stands as it came
        import glosscorpus
        c = sqlite3.connect(os.path.join(lookup.DICT_DIR, "en.db"))
        c.executemany("INSERT INTO entry (id, headword, pos, sense) VALUES (?, ?, ?, ?)",
                      [(40, "pull", "verb", "to draw"), (41, "pulled", "adj", "drawn"), (42, "tug", "verb", "pull")])
        c.executemany("INSERT INTO form (form, entry_id) VALUES (?, ?)", [("pulled", 40), ("pulled", 41)])
        c.commit()
        c.close()
        c = sqlite3.connect(os.path.join(self.d, "fa.db"))
        c.execute("INSERT INTO entry (id, headword, pos, sense, sense_tags) VALUES (5, 'کشید', 'verb', 'to tug', '')")
        c.execute("INSERT INTO form (form, entry_id) VALUES ('کشید', 5)")
        c.commit()
        c.close()
        got = {"equivalents": [{"text": "pulled", "count": 40, "share": 0.6, "earned": 1},
                               {"text": "dragged", "count": 9, "share": 0.1, "earned": 1}]}
        with mock.patch.object(glosscorpus, "details", return_value=got):
            ss = LX.senses("fa", "en", "کشید")
        said = [e["text"] for s in ss for e in s["equivalents"] if "corpus" in {p["kind"] for p in e["proof"]}]
        self.assertIn("pull", said)
        self.assertNotIn("pulled", said)
        self.assertIn("dragged", said)

    def test_an_english_word_s_commonest_entry_first_and_a_marked_row_its_forms(self):
        # en -> it: "over" by its function word's entry first (the preposition's), never the adjective's "Hopeless"
        # (disperato) first because its entry came first; "tuo m tua f tuoi m pl tue" is its forms (dict's
        # glossline.table_items), never one equivalent
        c = sqlite3.connect(os.path.join(lookup.DICT_DIR, "en.db"))
        c.executemany("INSERT INTO entry (id, headword, pos, sense) VALUES (?, ?, ?, ?)",
                      [(30, "over", "adj", "Hopeless; irrecoverable."), (31, "over", "prep", "Above; across."),
                       (32, "hopeless", "adj", "without hope"), (33, "above", "prep", "higher than"),
                       (34, "your", "det", "belonging to you")])
        c.executemany("INSERT INTO translation (entry_id, line, heading, sense, lang, word, folded) "
                      "VALUES (?, ?, ?, ?, ?, ?, ?)",
                      [(30, 0, 0, "finished", "it", "finito", "finito"), (30, 1, 0, "past", "it", "passato", "passato"),
                       (31, 0, 0, "above", "it", "sopra", "sopra"), (31, 1, 0, "across", "it", "attraverso", "attraverso"),
                       (31, 2, 0, "more than", "it", "oltre", "oltre"), (31, 3, 0, "on", "it", "su", "su"),
                       (32, 0, 0, "without hope", "it", "disperato", "disperato"),
                       (33, 0, 0, "higher than", "it", "sopra", "sopra"),
                       (34, 0, 0, "belonging to you", "it", "tuo m tua f tuoi m pl tue", "tuo m tua f tuoi m pl tue")])
        c.commit()
        c.close()
        LX._EN_CACHE.clear()
        self.assertEqual(LX._pivot("your", "it"), ["tuo", "tua"])
        got = LX.senses("en", "it", "over")
        self.assertEqual([e["text"] for e in got[0]["equivalents"]][:1], ["sopra"], got)

    def test_the_short_items_of_a_line(self):
        self.assertEqual(LX.short_items("hand (side; part, camp; direction)"), ["hand"])
        self.assertEqual(LX.short_items("to grab, to grip; to take, to get"), ["to grab", "to grip", "to take"])
        self.assertEqual(LX.short_items("e.g. seat, bench"), ["seat", "bench"])
        self.assertEqual(LX.short_items("plural of کتاب"), [])

    def test_a_compile_opens_no_language_file_the_digest_leaves_out(self):
        # a real compile in a Python of its own (nothing kept in memory yet), with a pack (the grammar words), an own
        # dictionary read by the new lookup (letters, pointers, the spoken tables) and a word nothing holds
        self.pack()
        self.own()
        child = """
import json, os, sys
sys.path.insert(0, %(lib)r)
seen = set()
sys.addaudithook(lambda ev, a: seen.add(os.path.realpath(a[0])) if ev == "open" and isinstance(a[0], str) else None)
import langstamp, lookup, corpus, wordpack, owndict, resolve, glosslexicon as LX
lookup.DICT_DIR = %(d)r
corpus.CORPUS_DIR = wordpack.CORPUS_DIR = %(cor)r
owndict._declared = lambda c: [{"key": "wiktionary", "name": "w", "format": "kaikki"}] if c == "fa" else []
resolve._FORCED["fa"] = True
seen.clear()
for w in ("شیر", "الان", "چطوره", "شیرها"):
    LX._compile("fa", "en", w)
    LX._compile("fa", "it", w)
counted = {os.path.realpath(p) for c in ("fa", "en", "it") for p in langstamp.files(c)}
counted |= {p for p in seen for c in ("fa", "en", "it") if langstamp.counts(os.path.basename(p), c)}   # one asked for, not there
root = os.path.dirname(os.path.realpath(langstamp.LIB))
mine = {p for p in seen if p.startswith((os.path.join(root, "lib"), os.path.join(root, "docs"))) and not p.endswith((".py", ".pyc"))}
print(json.dumps([sorted(mine & counted), sorted(mine - counted)]))
""" % {"lib": os.path.join(ROOT, "lib"), "d": self.d, "cor": self.cor}
        import subprocess
        got = subprocess.run([sys.executable, "-c", child], capture_output=True, text=True)
        self.assertEqual(got.returncode, 0, got.stderr[-2000:])
        counted, forgotten = json.loads(got.stdout.splitlines()[-1])
        self.assertEqual(forgotten, [], "read by a compile, and in neither langstamp.COMPILED nor kinds.json's `compiled`")
        self.assertIn("fa.chunk.json", [os.path.basename(p) for p in counted])      # (the compile did reach them)
        self.assertIn("letters.json", [os.path.basename(p) for p in counted])


class TheLookupChosen(unittest.TestCase):
    """The lookup a person chose for a language (Settings, dict_lookup:<code>) decides what its own dictionary answers
    a compile, so it is in that language's stamp.  Before (a0.8.7, 12-27) a changed choice kept the old words."""

    def test_a_changed_choice_compiles_that_language_again_and_no_other(self):
        import prefs
        import resolve
        chose = {}
        with mock.patch.object(prefs, "lookup_choice", lambda c: chose.get(c, "")), \
                mock.patch.object(resolve, "OWN_READER", None), mock.patch.dict(resolve._FORCED, clear=True):
            for code, other in (("fa", "it"), ("it", "fa"), ("tr", "fa")):
                with self.subTest(code=code):
                    chose.clear()
                    none, apart = LX.sources_stamp(code, "en"), LX.sources_stamp(other, "en")
                    of = {}
                    for v in ("established", "new", "both"):
                        chose[code] = v
                        of[v] = LX.sources_stamp(code, "en")
                        self.assertEqual(LX.sources_stamp(other, "en"), apart)
                    self.assertNotEqual(of["established"], of["new"])
                    self.assertEqual(of["both"], none, "both: a compile takes the default, as with none chosen")
                    self.assertEqual(none, of[resolve.default_lookup(code)], "the default chosen by name: the same words")


class TheLanguagesDataFiles(unittest.TestCase):
    """lib/langstamp.py: a word compiled before a language's data file was improved is compiled again.  Before
    (a0.8.7, 12-26) the stamp read <code>.lookup.json alone: letters, grammar words, pointers could be improved and
    the glossing kept the old words."""

    def setUp(self):
        import json
        import langstamp
        self.S = langstamp
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root)
        self.addCleanup(langstamp.begin)            # (after the paths are put back: cleanups run last first)
        with open(os.path.join(ROOT, "docs", "language-data", "kinds.json"), encoding="utf-8") as f:
            self.kinds = json.load(f)["kinds"]
        for k in self.kinds:
            for pat in k["files"]:
                os.makedirs(os.path.dirname(self.path(pat)), exist_ok=True)
        for name, rel in (("LANG_DIR", "lib/lang"), ("DOCS_DIR", "docs/lang"), ("LETTERS", "lib/letters.json"),
                          ("REGISTRY", "lib/languages.json"), ("PERSONAL", "config/languages.json")):
            p = mock.patch.object(langstamp, name, os.path.join(self.root, rel))
            p.start()
            self.addCleanup(p.stop)

    def path(self, pattern, code="xx"):
        """A file of a made-up language that the manifest's pattern names."""
        rel = re.sub(r"\(\?P<code>(?:[^()]|\([^()]*\))*\)", code, pattern)
        rel = rel.replace("[a-z]{2,3}", "en").replace("[a-z_]+", "some").replace(".+", "some")
        rel = re.sub(r"\(\?:([^|)]*)[^)]*\)", r"\1", rel).replace("\\", "")
        self.assertTrue(re.fullmatch(pattern, rel), (pattern, rel))
        return os.path.join(self.root, rel)

    def put(self, path, n, note="a note", code="xx"):
        """The made-up file in its own form, holding the word `n`, with a note."""
        import json
        if path.endswith(".md"):
            text = "%s\n\n## Never gloss\n\n```\nla %s\n```\n\n## Chunking\n" % (note, n)
        elif path.endswith(".json"):
            row = {"_why": note, "words": [n]}
            text = json.dumps({"_comment": note, code: row} if os.path.basename(path) in (
                "letters.json", "languages.json") else row)
        else:
            text = "# %s\n%s\tx\n" % (note, n)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def fresh(self, code="xx"):
        """The digest as a Parseh started now would have it."""
        self.S.begin()
        return self.S.digest(code)

    def test_every_kind_a_word_is_compiled_from_moves_it_and_no_other_does(self):
        import written
        for k in self.kinds:
            self.assertIsInstance(k.get("compiled"), list, "%s: kinds.json does not say what is compiled from it" % k["key"])
            self.assertLessEqual(set(k["compiled"]), set(k["files"]), k["key"])
            for pat in k["files"]:
                with self.subTest(kind=k["key"], file=pat):
                    p = self.path(pat)
                    if k["key"] == "written":        # its own part of the stamp, there while its switch is on
                        with mock.patch.multiple(written, WRITTEN_ENTRIES=True, DIR=os.path.dirname(p)):
                            stamp = lambda: written.stamp_part("xx", "en")    # noqa: E731
                            self.put(p, "one")
                            one = stamp()
                            self.put(p, "another")
                            (self.assertNotEqual if pat in k["compiled"] else self.assertEqual)(one, stamp())
                        continue
                    self.put(p, "one")
                    one = self.fresh()
                    self.put(p, "two")
                    if pat in k["compiled"]:
                        self.assertNotEqual(one, self.fresh(), "the compiled words stay old")
                        self.put(p, "two", note="another note")
                        two = self.fresh()
                        self.put(p, "two")
                        self.assertEqual(two, self.fresh(), "a note is no data")
                    else:
                        self.assertEqual(one, self.fresh())

    def test_only_that_languages_words_go_old(self):
        for name in ("lib/letters.json", "lib/lang/xx.chunk.json", "lib/languages.json"):
            p = os.path.join(self.root, name)
            self.put(p, "one")
            mine, other = self.fresh(), self.S.digest("yy")
            self.put(p, "two")
            self.assertNotEqual(mine, self.fresh(), name)
            self.assertEqual(other, self.S.digest("yy"), name)

    def test_a_varietys_file_counts_for_its_language(self):
        one = self.fresh()
        self.put(os.path.join(self.root, "lib/lang/xx.vv.lookup.json"), "one")
        self.assertNotEqual(one, self.fresh())
        self.assertEqual(self.S.digest("xx"), self.S.digest("xx.vv"))

    def test_the_stamp_holds_the_texts_language_and_the_learners(self):
        for code in ("fa", "it"):
            p = os.path.join(self.root, "lib/lang/%s.lookup.json" % code)
            self.put(p, "one", code=code)
            self.S.begin()
            one = LX.sources_stamp("fa", "it")
            self.put(p, "two", code=code)
            self.S.begin()
            self.assertNotEqual(one, LX.sources_stamp("fa", "it"), code)

    def test_a_file_edited_while_parseh_runs_is_compiled_again_at_the_next_start(self):
        # the modules hold the old file until the next start, so what is compiled now is compiled by the old rules:
        # it must not carry the stamp the next start will ask for
        p = os.path.join(self.root, "lib/lang/xx.grammar.json")
        self.put(p, "one")
        asked = self.fresh()                        # asked for before the edit: kept for the run
        self.put(p, "another")
        self.assertEqual(asked, self.S.digest("xx"))
        self.assertNotEqual(asked, self.fresh())
        self.put(p, "one")
        self.S.begin()
        self.put(p, "another")                      # edited before the digest was first asked for
        meanwhile = self.S.digest("xx")
        self.assertNotIn(meanwhile, (asked, self.fresh()))


class TheBilingualDictionaryIsNamed(unittest.TestCase):
    """A0.8.7, the coordinator's credit ruling: what a glossing record keeps of a bilingual sense names WHICH
    dictionary it came from ("dict": the file's code, dict/<code>.db), and glosslexicon.dict_credit(code) gives that
    dictionary's credit in owndict.credit's shape, read from the file's own meta, so a book that quotes it says whose."""

    def test_the_kept_sense_names_its_dictionary(self):
        sys.path.insert(0, os.path.join(ROOT, "tests"))
        from installed import needs_dictionaries
        needs_dictionaries(self, "fa", "en")
        import glossing, glossjob
        g = glossing.read_sentence("fa", "en", "کتاب را روی میز گذاشتم", levels=["dictionary"])
        bi = [w for w in g["words"] if (w.get("sense") or {}).get("source") == "bilingual"]
        self.assertTrue(bi, [w.get("sense") for w in g["words"]])
        for w in bi:
            self.assertEqual(w["sense"].get("dict"), "fa", w["sense"])
            self.assertEqual(glossjob.slim_word(w)["sense"].get("dict"), "fa")

    def test_the_credit_is_the_file_s_own(self):
        from unittest import mock
        import lookup
        with tempfile.TemporaryDirectory() as td:
            c = sqlite3.connect(os.path.join(td, "fa.db"))
            c.execute("CREATE TABLE meta (key TEXT, value TEXT)")
            c.executemany("INSERT INTO meta VALUES (?, ?)", [
                ("source", "Wiktionary, extracted by kaikki.org (wiktextract)"), ("licence", "CC BY-SA 4.0"),
                ("url", "https://kaikki.org/dictionary/Persian/kaikki.org-dictionary-Persian.jsonl"), ("built", "2026-12-07")])
            c.commit()
            c.close()
            with mock.patch.object(lookup, "DICT_DIR", td):
                self.assertEqual(LX.dict_credit("fa"), {
                    "key": "fa", "name": "Wiktionary, extracted by kaikki.org (wiktextract)",
                    # home: the page the file is listed on, never the file (a tap would start its download)
                    "home": "https://kaikki.org/dictionary/Persian/", "licence": "CC BY-SA 4.0"})
                self.assertIsNone(LX.dict_credit("tr"))      # no dictionary here
                self.assertIsNone(LX.dict_credit(""))
            # a "home" the builder wrote in the meta is taken as it is
            c = sqlite3.connect(os.path.join(td, "fa.db"))
            c.execute("INSERT INTO meta VALUES ('home', 'https://example.org/fa')")
            c.commit()
            c.close()
            with mock.patch.object(lookup, "DICT_DIR", td):
                self.assertEqual(LX.dict_credit("fa")["home"], "https://example.org/fa")
            # a source the table doesn't know gets no link, never its data file
            c = sqlite3.connect(os.path.join(td, "fa.db"))
            c.execute("DELETE FROM meta WHERE key IN ('home', 'source')")
            c.execute("INSERT INTO meta VALUES ('source', 'Somebody else')")
            c.commit()
            c.close()
            with mock.patch.object(lookup, "DICT_DIR", td):
                self.assertNotIn("home", LX.dict_credit("fa"))

    def test_no_installed_dictionary_links_its_data_file(self):
        import lookup
        found = [f[:-3] for f in sorted(os.listdir(lookup.DICT_DIR)) if f.endswith(".db") and ".own." not in f
                 and ".sounds." not in f]
        if not found:
            self.skipTest("needs an installed dictionary (dict/<code>.db)")
        for code in found:
            home = (LX.dict_credit(code) or {}).get("home", "")
            self.assertFalse(re.search(r"\.(jsonl|json|gz|bz2|xz|zip|db|xml)$", home), (code, home))



class TheStoreFollowsTheLaunchersVariable(unittest.TestCase):
    """lexicon/ is the install's own store (personal, like dict/): a launcher that runs Parseh from a copy points it
    with ONE variable, PARSEH_LEXICON_DIR, and every file of the store follows it (the lexicon, the translations',
    the scores', the writer's, the corpus counts): nothing is written under the checkout."""

    def test_every_file_of_the_store_follows_the_variable(self):
        import subprocess
        with tempfile.TemporaryDirectory() as d:
            code = ("import json, glosslexicon, glosscorpus, glosstranslate, glossscore; "
                    "print(json.dumps([glosslexicon.LEXICON_DIR, glosscorpus.LEXICON_DIR, glosslexicon.path_for('fa', 'en'), "
                    "glosstranslate.path_for('fa', 'en'), glossscore.path_for('fa', 'en'), "
                    "glosscorpus.path_for('fa', 'en')]))")
            env = dict(os.environ, PARSEH_LEXICON_DIR=d)
            out = subprocess.run([sys.executable, "-c", code], cwd=os.path.join(os.path.dirname(LX.__file__)),
                                 env=env, capture_output=True, text=True, timeout=120)
            self.assertEqual(out.returncode, 0, out.stderr[-800:])
            got = __import__("json").loads(out.stdout.strip().splitlines()[-1])
            for p in got:
                if p:
                    self.assertTrue(os.path.realpath(p).startswith(os.path.realpath(d)), (p, d))

    def test_without_it_the_install_folder(self):
        import sandbox                  # the install folder's lexicon/, where the runner's sandbox shows it
        self.assertEqual(os.environ.get("PARSEH_LEXICON_DIR") is None and os.path.realpath(LX.LEXICON_DIR),
                         os.environ.get("PARSEH_LEXICON_DIR") is None and
                         os.path.realpath(str(sandbox.place("lexicon"))))

if __name__ == "__main__":
    unittest.main()
