# SPDX-License-Identifier: GPL-3.0-or-later
"""A bundle that carries a glossing record names the own dictionaries whose words the record holds (a0.8.7).

    python3 -m unittest discover -s tests -p test_bundle_credits.py

A chosen sense is kept in glossing.json as {"source", "definition"} -- the own dictionary's words -- or as
{"source", "entry", "line"}, which says where the sense stands (lib/glossjob.py, _sense_kept); a bilingual one as
{"source": "bilingual", "entry", "line", "dict"}.  The equivalents Parseh wrote came from those dictionaries, under
their licences (Wiktionary's is CC BY-SA, which asks that the name and the licence go wherever the text goes), so
the bundle names each source in its manifest, held or pointed at (the coordinator's ruling), with the credit
exactly as the dictionaries' own functions give it (owndict.credit, glosslexicon.dict_credit; lib/glosscredits.py).
A source marked "derive": false is never among them: the lexicon takes nothing from it, and a record that named it
would be a fault, which the bundle refuses to carry rather than carry quietly.
"""
import io
import json
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for folder in ("lib",):
    sys.path.insert(0, str(ROOT / folder))
import bundle  # noqa: E402
import glosslexicon  # noqa: E402

MINI_FA = ROOT / "tests" / "fixtures" / "books" / "persian" / "mini-fa"
REGISTRY = json.loads((ROOT / "lib" / "languages.json").read_text(encoding="utf-8"))


def declared_credit(key):
    """The credit of an own source exactly as lib/languages.json writes it (read here from the file itself, not
    through the code under test)."""
    code, _, name = key.partition(".")
    langs = REGISTRY.get("languages", REGISTRY)
    for x in langs[code].get("own_dicts") or ():
        if x["key"] == name:
            return x
    raise KeyError(key)


def record(*senses):
    """A glossing.json as glossjob writes it: one chunk, one word per sense given."""
    words = [{"lemma": "دست", "upos": "NOUN", "span": [0, 3], "equivalent": "hand", "sense": s} for s in senses]
    return {"v": 1, "chunks": {"1#0": {"fa": "دست", "evidence": {"words": list(range(len(words)))},
                                        "words": words}}}


def packed(rec, data_too=False):
    with tempfile.TemporaryDirectory() as td:
        book = Path(td) / "books" / "persian" / "mini-fa"
        shutil.copytree(MINI_FA, book, ignore=shutil.ignore_patterns("reader"))
        if rec is not None:
            (book / "glossing.json").write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
        data, _name = bundle.pack_book(str(book), audio="text")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        got = json.loads(z.read(bundle.MANIFEST)), z.namelist()
    return got + (data,) if data_too else got


class Credits(unittest.TestCase):
    def test_a_record_quoting_a_definition_names_its_source_credit_and_licence(self):
        man, names = packed(record({"source": "fa.wiktionary", "definition": "عضوی از بدن"}))
        self.assertIn("mini-fa/glossing.json", names)
        x = declared_credit("fa.wiktionary")
        self.assertEqual(man.get("credits"), [{"key": "fa.wiktionary", "name": x["name"],
                                               "by": x["credit"]["by"], "home": x["credit"]["home"],
                                               "licence": x["credit"]["licence"]}])

    def test_the_bundle_with_its_credits_installs_and_the_record_arrives(self):
        rec = record({"source": "fa.wiktionary", "definition": "عضوی از بدن"})
        man, _names, data = packed(rec, data_too=True)
        self.assertTrue(man.get("credits"))
        with tempfile.TemporaryDirectory() as td:
            r = bundle.install(data, root=Path(td))
            self.assertTrue(r.get("ok"), r)
            got = json.loads((Path(td) / r["dir"] / "glossing.json").read_text(encoding="utf-8"))
            # and what the receiving computer names comes from the record it now holds
            self.assertEqual(bundle.record_credits(got, "fa"), man["credits"])

    def test_each_source_once_however_many_senses_quote_it(self):
        man, _ = packed(record({"source": "fa.wiktionary", "definition": "عضوی از بدن"},
                               {"source": "fa.wiktionary", "definition": "قاعده، روش."}))
        self.assertEqual([c["key"] for c in man.get("credits") or ()], ["fa.wiktionary"])

    def test_a_sense_that_only_points_into_an_own_dictionary_names_it_too(self):
        # the ruling: a gloss chosen from an entry names where the entry came from, its text held or not
        man, _ = packed(record({"source": "fa.wiktionary", "entry": "fa.wiktionary:12", "line": 2}))
        self.assertEqual([c["key"] for c in man.get("credits") or ()], ["fa.wiktionary"])

    def test_a_bilingual_sense_names_its_dictionary_through_dict_credit(self):
        said = {"key": "fa", "name": "Wiktionary, extracted by kaikki.org (wiktextract)", "licence": "CC BY-SA 4.0",
                "home": "https://kaikki.org/"}
        asked = []
        with mock.patch.object(glosslexicon, "dict_credit", side_effect=lambda c: asked.append(c) or dict(said),
                               create=True):
            man, _ = packed(record({"source": "bilingual", "entry": "181", "line": 0, "dict": "fa"},
                                   {"source": "fa.wiktionary", "entry": "fa.wiktionary:3", "line": 0}))
            # a record written before "dict": the book's own language's dictionary
            old = bundle.record_credits(record({"source": "bilingual", "entry": "181", "line": 0}), "fa")
        self.assertEqual([c["key"] for c in man["credits"]], ["fa.wiktionary", "fa"], "own ones first")
        self.assertEqual(man["credits"][1], said)
        self.assertEqual(old, [said])
        self.assertEqual(set(asked), {"fa"})

    def test_a_record_naming_none_has_no_list(self):
        # what an LLM or the person glossed has no kept sense: Parseh copied nothing in
        man, names = packed({"v": 1, "chunks": {"1#0": {"fa": "دست", "evidence": {"by": "llm"}}}})
        self.assertIn("mini-fa/glossing.json", names)
        self.assertNotIn("credits", man)

    def test_a_book_with_no_record_has_no_list(self):
        man, _ = packed(None)
        self.assertNotIn("credits", man)

    def test_a_source_never_derived_from_is_never_among_them(self):
        never = [("%s.%s" % (code, x["key"])) for code, L in REGISTRY.get("languages", REGISTRY).items()
                 if isinstance(L, dict) for x in L.get("own_dicts") or () if x.get("derive") is False]
        self.assertTrue(never, "lib/languages.json marks at least one source \"derive\": false (zh.moe)")
        for key in never:
            for sense in ({"source": key, "definition": "a definition"},
                          {"source": key, "entry": key + ":1", "line": 0}):
                with self.subTest(key=key, sense=sense):
                    with self.assertRaises(bundle.BundleError):
                        bundle.record_credits(record(sense), key.partition(".")[0])


if __name__ == "__main__":
    unittest.main()
