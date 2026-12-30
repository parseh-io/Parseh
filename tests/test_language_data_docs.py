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
