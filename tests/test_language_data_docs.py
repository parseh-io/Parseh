# SPDX-License-Identifier: GPL-3.0-or-later
"""EVERY KIND OF PER-LANGUAGE DATA HAS A PAGE THAT STAYS TRUE (a0.8.7, docs/language-data/).

    python3 -m unittest tests.test_language_data_docs

The kinds are declared in docs/language-data/kinds.json; tools/langdata/tables.py counts what each language has.

1. Every file of language data belongs to exactly one kind, and every kind has a page: a new file without one fails.
2. Every page has the six parts, names every reader, every file and every key of its files, and its links lead
   somewhere.  A kind for which a file alone is not enough says so, with the lines.
3. The tables of languages are what is on disk (mend: python3 tools/langdata/tables.py).
4. Every file says how it was made: in itself, and in a row of its page's part 3.
5. A MADE-UP LANGUAGE, added as a person adds one (a row in config/languages.json of a copied tree), behaves with no
   file as the page says, and has each file read with no line of code changed.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
DOCS = os.path.join(REPO, "docs", "language-data")
sys.path.insert(0, os.path.join(REPO, "tools", "langdata"))
import tables                            # noqa: E402

PARTS = ["## 1. What it is, and who reads it", "## 2. The form, field by field",
         "## 3. How each file was made, and where it stopped", "## 4. Making one for a new language",
         "## 5. Enlarging one language's file", "## 6. Which languages have it"]
NOT_ALONE = "## Not yet a file alone"

# language data outside the roots, and the names a new file of it would have: one that no kind claims is an orphan
LOOKS_LIKE_DATA = re.compile(r"lib/(?:[^/]+\.json|[a-z]+pins\.py|outside/[^/]+\.(?:json|gz|tsv)|verbs/[^/]+\.py)")
CODES = r"(?:%s)" % "|".join(tables.registry())
NAMED_BY_LANGUAGE = re.compile(r"(?:lib|data|markdown)/(?:.*/)?%s(?:[.-][^/]*)?\.(?:json|tsv|txt|md)" % CODES)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def part(text, n):
    a = text.index(PARTS[n - 1])
    m = re.search(r"^## ", text[a + 3:], re.M)
    return text[a:a + 3 + m.start()] if m else text[a:]


class Pages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.man = tables.manifest()
        cls.kinds = cls.man["kinds"]
        cls.tree = tables.tree()

    def each(self, check):
        """`check(kind, the page's text)` for every kind, a failure of one hiding no other's."""
        for k in self.kinds:
            p = os.path.join(DOCS, k["page"])
            with self.subTest(kind=k["key"]):
                self.assertTrue(os.path.isfile(p), "no page docs/language-data/%s" % k["page"])
                check(k, read(p))

    def test_every_file_belongs_to_one_kind(self):
        """A new language-data file no page speaks of is named here: give it a kind in kinds.json, and a page."""
        bad = {}
        for f in self.tree:
            if f in self.man["engine"]:
                continue
            of = [k["key"] for k in self.kinds if any(re.fullmatch(p, f) for p in k["files"])]
            data = (any(f.startswith(r) for r in self.man["roots"]) or LOOKS_LIKE_DATA.fullmatch(f)
                    or NAMED_BY_LANGUAGE.fullmatch(f))
            if len(of) > 1 or (data and not of):
                bad[f] = of
        self.assertEqual(bad, {})

    def test_every_pattern_finds_a_file(self):
        for k in self.kinds:
            for p in k["files"]:
                self.assertTrue(any(re.fullmatch(p, f) for f in self.tree), "%s: %s finds nothing" % (k["key"], p))

    def test_the_six_parts(self):
        def check(k, text):
            at = [text.find("\n%s\n" % h) for h in PARTS]
            self.assertNotIn(-1, at, "missing: %s" % [h for h, a in zip(PARTS, at) if a < 0])
            self.assertEqual(at, sorted(at))
            for n in range(1, 7):
                self.assertGreater(len(part(text, n)), 150, "part %d says nothing" % n)
            self.assertEqual("\n%s\n" % NOT_ALONE in text, not k["alone"],
                             "`alone` in kinds.json and the page's section must agree")
        self.each(check)

    def test_the_readers_exist_and_are_named(self):
        def check(k, text):
            one = part(text, 1)
            for r in k["readers"]:
                path, _, fn = r.partition(":")
                self.assertTrue(os.path.isfile(os.path.join(REPO, path)), r)
                if fn:
                    self.assertRegex(read(os.path.join(REPO, path)), r"(?m)^\s*def %s\(" % re.escape(fn), r)
                    self.assertIn(fn, one)
                self.assertIn(os.path.basename(path), one, "part 1 does not name %s" % r)
        self.each(check)

    def test_every_key_of_the_files_is_explained(self):
        """The form is documented whole: each top-level key of each JSON file, underscored notes aside."""
        def check(k, text):
            two, missing = part(text, 2), set()
            if k["by"] not in ("name", "keys"):
                return
            for f, code in tables.files(k, self.tree):
                if not f.endswith(".json") or not (code or k["by"] == "keys"):
                    continue
                doc = json.loads(read(os.path.join(REPO, f)))
                keys = {x for c, row in doc.items() if re.fullmatch(r"[a-z]{2,3}", c) for x in row} \
                    if k["by"] == "keys" else set(doc)
                missing |= {x for x in keys if not x.startswith("_") and "`%s`" % x not in two}
            self.assertEqual(sorted(missing), [])
        self.each(check)

    def test_every_file_says_how_it_was_made(self):
        """In part 3, a mention of the file; and in a JSON file of its own, a note."""
        def check(k, text):
            three = part(text, 3)
            for f, code in tables.files(k, self.tree):
                self.assertIn("`%s`" % os.path.basename(f), three, "part 3 has no word on %s" % f)
                if f.startswith("lib/lang/") and f.endswith(".json"):
                    doc = json.loads(read(os.path.join(REPO, f)))
                    self.assertTrue(any(x.startswith("_") or x in ("about", "source") for x in doc),
                                    "%s has no note of its own" % f)
        self.each(check)

    def test_the_tables_are_what_is_on_disk(self):
        stale = [os.path.relpath(p, REPO) for p, old, new in tables.pages() if old != new]
        self.assertEqual(stale, [], "run: python3 tools/langdata/tables.py")

    def test_no_public_file_points_into_the_planning_folder(self):
        # TODOs/ is on one computer and in no copy of Parseh: a file that sends its reader there sends them nowhere
        got = subprocess.run(["git", "grep", "-nF", "TODOs" + "/", "--", "lib", "docs", "html-guide", "data"], cwd=REPO,
                             capture_output=True, text=True)
        if got.returncode > 1:
            self.skipTest("no git here")
        self.assertEqual([ln[:160] for ln in got.stdout.splitlines()], [],
                         "say the thing itself, or name a file of the repository")

    def test_the_links_lead_somewhere(self):
        for name in sorted(os.listdir(DOCS)):
            if not name.endswith(".md"):
                continue
            text = read(os.path.join(DOCS, name))
            for to in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", text):
                if "://" not in to:
                    self.assertTrue(os.path.exists(os.path.join(DOCS, to)), "%s: %s" % (name, to))
            for f in set(re.findall(r"`((?:lib|tests|tools|docs|data|markdown|youtube)/[\w./-]+\.\w+)`", text)):
                self.assertTrue(os.path.exists(os.path.join(REPO, f)), "%s names %s" % (name, f))
            self.assertNotRegex(text, r"local_[0-9a-f]{8}|TODOs/|/home/|/run/media", name)

    def test_the_way_in(self):
        """docs/languages.md's "Adding a language" and the written database's page lead to the index."""
        a = read(os.path.join(REPO, "docs", "languages.md"))
        adding = a[a.index("## 10. Adding a language"):a.index("## 11. ")]
        self.assertIn("(language-data/README.md)", adding)
        self.assertIn("(language-data/README.md)", read(os.path.join(REPO, "docs", "written-database.md")))
        idx = read(os.path.join(DOCS, "README.md"))
        for k in self.kinds:
            self.assertIn("(%s)" % k["page"], idx)
        self.assertIn("(in-code.md)", idx)

    def test_the_tables_in_the_code_are_found(self):
        """The checklist of in-code.md is read from the code: known tables of three shapes are in it, field names are not."""
        got = {(f, n): has for f, n, has in tables.in_code(self.tree)}
        self.assertEqual(got[("lib/glossback.py", "BACKWARDS")], ["fa", "tr", "es"])           # frozenset((...))
        self.assertIn("de", got[("lib/wordgen.py", "CAPITAL_NOUNS")])                          # {...}
        self.assertIn("fa", got[("lib/glossspan.py", "NEG_WORDS")])                            # {code: ...}
        self.assertFalse(("lib/texesc.py", "TEXT_FIELDS") in got, "a chunk's field names are no languages")


# ---------------------------------------------------------------- a made-up language, in a copied tree
# kind -> (the file, relative to the tree; what is written in it; what is asked; the answer with no file; with it).
# A file given as (path, fn) is a shipped table one row is added to.
ROW = {"word": "zzprobe", "say": [{"en": ["made up"]}]}
PROBES = {
    "chunk": ("lib/lang/xx.chunk.json", {"function_words": {"ADP": ["zzprobe"]}, "question_words": ["zzask"]},
              "import chunker, glossunits; out = [chunker.rules('xx').get('question_words'), "
              "sorted(glossunits.grammar_words('xx'))]", [None, []], [["zzask"], ["zzprobe"]]),
    "lookup": ("lib/lang/xx.lookup.json", {"affixes": [{"suffix": "zz"}], "pointers":
                                           [{"pattern": "see (?P<to>.+)", "why": "a pointer"}]},
               "import lookup, resolve, lookupboth; r = lookup.rules('xx'); out = [r['fold'], r['affixes'], "
               "[w for _, w, _ in resolve.pointers('xx')], lookupboth.has_new('xx')]",
               ["", [], [], False], ["", [{"suffix": "zz"}], ["a pointer"], True]),
    "gloss": ("lib/lang/xx.gloss.json", {"rows": [ROW]},
              "import glossgrammar; out = [r['word'] for r in glossgrammar.table('xx')['rows']]", [], ["zzprobe"]),
    "grammar": ("lib/lang/xx.grammar.json", {"grammar_words": {"PRON": ["zzprobe"]}},
                "import glossunits; out = sorted(glossunits.grammar_words('xx'))", [], ["zzprobe"]),
    "names": ("lib/lang/xx.names.json", {"names": {"plural": "zzprobe"}},
              "import glossendings as g; out = g.NAMES.get('xx', {}).get('plural')", None, "zzprobe"),
    "ipa": ("lib/lang/xx.ipa.json", {"roman": {"map": {"a": "zz"}}},
            "import translit; out = translit.ipa_rules('xx')", {}, {"roman": {"map": {"a": "zz"}}}),
    "romaji": ("lib/lang/xx.romaji.json", {"kana": {"か": "ka"}},
               "import translit; out = translit.romaji_rules('xx')", None, {"kana": {"か": "ka"}}),
    "tex": ("lib/lang/xx.tex", "\\renewcommand{\\FrankVbPres}{zzpres}\n\\FrankHasBaretrue\n",
            "import newlang; out = [newlang.tex_switches('xx')['Bare']]", [False], [True]),
    "conventions": ("docs/lang/xx.md", "# Testish\n\n## 1. The words\n\nzzprobe\n",
                    "import languages, promptkit; f = promptkit._language_file(languages.get('xx')); "
                    "out = 'zzprobe' in str(f)", False, True),
    "written": ("data/written/xx-en.written.tsv", "head\tkind\tparts\tpos\tmeanings\trank\tbatch\tproof\n"
                "zzprobe\tword\tzzprobe\tNOUN\tmade up\t1\txx-b01\t{\"check\": \"kept\"}\n",
                "import writtensource as w; out = [w.glosses('xx')]", [[]], [["en"]]),
    "letters": (("lib/letters.json", lambda d: d.update(xx={"same": {"ż": "z"}})), None,
                "import letters; out = letters.fold('xx', 'ża')", "ża", "za"),
    "pairs": (("lib/glosspairs.json", lambda d: d["rows"].append({"pair": "xx-en", "joint": True})), None,
              "import glossing; out = glossing.translators_wanted('xx', 'en')", 0, 2),
    "blocked": (("lib/words-blocked.json", lambda d: d["sentences"].append({"lang": "xx", "src": "Zz probe."})), None,
                "import wordpack; out = sorted(wordpack.blocked_sentences('xx'))", [], ["zz probe."]),
    "registry": (("config/languages.json", lambda d: d["xx"].update(name="Probish")), None,
                 "import languages; out = languages.get('xx').name", "Testish", "Probish"),
    # not a file alone: the reader takes the file, and the page says what else is missing
    "forms": ("lib/lang/xx.forms.json", {"c": {"members": {"zzprobe": "y"}}},
              "import glossforms; out = glossforms._class('xx', 'c')", {}, {"zzprobe": "y"}),
    "words": ("lib/lang/xx.words.json", {"attach_back": ["zz"]},
              "import words; out = words.rules('xx')", {}, {"attach_back": ["zz"]}),
    "spoken": ("lib/lang/xx.spoken.say.json", {"words": {"a": "b"}},
               "import wordsound; out = wordsound._say_table('xx')", {}, {"words": {"a": "b"}}),
    "ownwiki": ("lib/lang/xx.ownwiki.json", {"pointers": [{"pattern": "see (?P<to>.+)", "why": "a pointer"}],
                                             "bare_title_is_its_word": True},
                "import resolve; out = [[w for _, w, _ in resolve.pointers('xx')], resolve.written_so('xx')]",
                [[], False], [["a pointer"], True]),
}


class MadeUpLanguage(unittest.TestCase):
    """Parseh copied, a language Testish added to it, and each kind's file put down for it."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="langdata-")
        cls.addClassCleanup(shutil.rmtree, cls.tmp, True)
        skip = shutil.ignore_patterns("__pycache__", "fonts", "mathjax", "*.woff2")
        shutil.copytree(os.path.join(REPO, "lib"), os.path.join(cls.tmp, "lib"), ignore=skip)
        shutil.copytree(os.path.join(REPO, "data"), os.path.join(cls.tmp, "data"), ignore=skip)
        shutil.copytree(os.path.join(REPO, "docs"), os.path.join(cls.tmp, "docs"), ignore=skip)
        shutil.copy(os.path.join(REPO, "VERSION"), cls.tmp)
        os.mkdir(os.path.join(cls.tmp, "config"))
        row = dict(tables.registry()["es"], name="Testish", native="Testish", folder="testish", tag="testish-xx",
                   iso3="xxt")
        row["anki"] = {k: v + 990000 if isinstance(v, int) else v for k, v in row["anki"].items()}
        row.pop("own_dicts", None)
        with open(os.path.join(cls.tmp, "config", "languages.json"), "w", encoding="utf-8") as f:
            json.dump({"_format": "parseh-languages/1", "xx": row}, f, ensure_ascii=False)

    def ask(self, code):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=os.path.join(self.tmp, "lib"))
        got = subprocess.run([sys.executable, "-c", code + "\nimport json; print('=>' + json.dumps(out))"],
                             cwd=self.tmp, env=env, capture_output=True, text=True, timeout=300)
        self.assertEqual(got.returncode, 0, got.stderr[-2000:])
        return json.loads(got.stdout.rsplit("=>", 1)[1])

    def test_no_file_then_a_file(self):
        for kind, (where, what, code, without, with_) in PROBES.items():
            with self.subTest(kind=kind):
                self.assertEqual(self.ask(code), without, "with no file")
                change = isinstance(where, tuple)
                path = os.path.join(self.tmp, where[0] if change else where)
                old = read(path) if change else None
                if change:
                    doc = json.loads(old)
                    where[1](doc)
                    what = doc
                try:
                    with open(path, "w", encoding="utf-8") as f:
                        f.write(what if isinstance(what, str) else json.dumps(what, ensure_ascii=False))
                    self.assertEqual(self.ask(code), with_, "with the file")
                finally:
                    if change:
                        with open(path, "w", encoding="utf-8") as f:
                            f.write(old)
                    else:
                        os.remove(path)

    def test_every_kind_that_promises_it_is_tried(self):
        want = {k["key"] for k in tables.manifest()["kinds"] if k["alone"]}
        self.assertEqual(sorted(want - set(PROBES)), [])


if __name__ == "__main__":
    unittest.main()
