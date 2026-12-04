# SPDX-License-Identifier: GPL-3.0-or-later
"""A collection Words no longer uses (the brief after the second evaluation,
workstream 3, decided with the owner on 2026-12-04: Wikivoyage's phrasebooks
leave Words).  None of that name is offered for any pair, fetched or drawn into
a pack; a corpus fetched with one is a corpus whose collections changed, and
its pair's page offers to get the sentences again; no page, sheet, licences
page or guide page names one.

    python3 -m unittest tests.test_outside_gone

Fixtures of its own (tests/test_outside_pack.py's), made in a temporary tree;
nothing is downloaded.
"""
import json
import os
import re
import sqlite3
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_outside_pack as P                                    # noqa: E402
from test_outside_pack import GV_CREDIT, GV_FORNO, TATOEBA_FORNO, add_outside  # noqa: E402
from test_wordpack import FILLER_IT                              # noqa: E402
import corpus          # noqa: E402
import languages       # noqa: E402
import outside         # noqa: E402
import wordgen         # noqa: E402
import wordpack        # noqa: E402
import wordspage       # noqa: E402
from outside import collect  # noqa: E402

ROOT = Path(HERE).parent
GONE = "phrasebook"
NAMES = re.compile(r"phrase\s*book|wikivoyage", re.I)
# a phrasebook's rows as a corpus fetched before the change holds them (group 1, its own credit)
PB_CREDIT = {"collection": "Wikivoyage", "licence": "CC BY-SA 4.0", "title": "Italian phrasebook",
             "link": "https://en.wikivoyage.org/wiki/Italian_phrasebook"}
PB_FORNO = [("Il forno è acceso, la cena è quasi pronta.", "The oven is on, dinner is almost ready."),
            ("Scusi, dov'è il forno del paese vicino?", "Excuse me, where is the bakery of the next village?")]


def every_pair():
    """(code, gloss) for every language of the registry, its varieties too, with every other one."""
    codes = []
    for L in languages.LANGS.values():
        codes.append(L.code)
        codes += ["%s.%s" % (L.code, v["key"]) for v in L.varieties]
    return [(a, b) for a in codes for b in languages.LANGS if a != b and a.split(".")[0] != b]


class NeverOffered(unittest.TestCase):
    def test_no_pair_is_offered_one(self):
        pairs = every_pair()
        self.assertIn(("ar.egy", "en"), pairs)
        for code, gloss in pairs:
            for c in collect.offered(code, gloss):
                self.assertNotEqual(c["key"], GONE, (code, gloss))
                self.assertNotRegex(c["name"] + " " + c["where"], NAMES, (code, gloss))

    def test_egyptian_arabic_gets_nothing_from_outside(self):
        # a variety gets only what is written in it, and nothing outside is written in Egyptian Arabic now
        self.assertEqual(collect.offered("ar.egy", "en"), [])
        self.assertEqual(collect.offered("en", "ar.egy"), [])

    def test_it_is_neither_a_group_nor_a_collection_any_more(self):
        self.assertNotIn(GONE, corpus.PAIR_GROUPS)
        self.assertNotIn(GONE, collect.TRANSLATED)
        self.assertNotIn(GONE, wordgen.COLLECTIONS)
        self.assertFalse(hasattr(outside, "PHRASEBOOK"))
        self.assertFalse((ROOT / "lib" / "outside" / ("%s.py" % GONE)).exists())


class NeverFetched(unittest.TestCase):
    def test_fetch_and_where_know_no_such_collection(self):
        with self.assertRaises(KeyError):
            list(collect.fetch(GONE, "fa", "en", "/nonexistent", outside.Counts()))
        self.assertEqual(collect.where(GONE, "fa", "en"), ("", ""))

    def test_a_choice_that_names_it_fetches_nothing_of_it(self):
        import getcorpus
        import tempfile
        with tempfile.TemporaryDirectory(prefix="parseh-outside-gone-") as tmp, \
                patch.object(corpus, "CORPUS_DIR", tmp):
            getcorpus.leave_out("es", "en", ["commonvoice"])
            got = getcorpus.collections_for("es", "en")
        self.assertTrue(got)
        self.assertNotIn(GONE, [c["key"] for c in got])


class Built(P.Tree):
    """tests/test_wordpack.py's temporary tree, the network refused (as test_outside_pack.Outside's,
    without its tests)."""
    def setUp(self):
        super().setUp()
        net = patch("urllib.request.urlopen", side_effect=OSError("no network in this test"))
        net.start()
        self.addCleanup(net.stop)


class NeverDrawn(Built):
    def forno_with_phrasebook(self):
        # a corpus fetched before the change: the phrasebook's rows sit in `xpair` and its row in `coll`
        self.corpus("it", "en", TATOEBA_FORNO[:1] + FILLER_IT, solos=[])
        add_outside("it", "en",
                    [(s, d, GONE, 1, "phrasebook:it:1:%d.1" % i, PB_CREDIT, 0) for i, (s, d) in enumerate(PB_FORNO)] +
                    [(s, d, "globalvoices", 2, "globalvoices:a:%d" % i, GV_CREDIT, 0) for i, (s, d) in enumerate(GV_FORNO)],
                    [(GONE, 1, "Wikivoyage", "CC BY-SA 4.0", "pairs", None),
                     ("globalvoices", 2, "Global Voices", "CC BY 3.0", "pairs", {"name": "Global Voices",
                                                                                 "licence": "CC BY 3.0"})])

    def test_a_pack_never_draws_a_phrasebook_row(self):
        self.forno_with_phrasebook()
        c = self.build()
        got = self.sents(c, "forno")
        refs = [s["ref"] for s in got]
        # the word is short of sentences: every other row of the corpus is drawn, the phrasebook's never
        self.assertTrue(any(r.startswith("globalvoices:") for r in refs), refs)
        self.assertFalse([r for r in refs if r.startswith(GONE)], refs)
        every = [dict(r) for r in c.execute("SELECT ref, origin FROM sent")]
        self.assertFalse([s for s in every if (s["ref"] or "").startswith(GONE) or NAMES.search(s["origin"] or "")])
        self.assertNotIn(GONE, wordpack.about("it", "en")["has"].get("collections") or {})


class CollectionsChanged(Built):
    def corpus_fetched_with_it(self, state):
        self.corpus("es", "en", [("El horno está caliente ahora.", "The oven is hot now.")], solos=[])
        add_outside("es", "en", [("El horno está listo, la cena también.", "The oven is ready, dinner too.",
                                  GONE, 1, "phrasebook:es:1:1.1", PB_CREDIT, 0)],
                    [(GONE, 1, "Wikivoyage", "CC BY-SA 4.0", "pairs", None)])
        c = sqlite3.connect(corpus.path_for("es", "en"))
        c.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('outside', ?)", (json.dumps(state),))
        c.commit()
        c.close()

    def test_the_page_offers_to_get_the_sentences_again_and_names_none(self):
        self.corpus_fetched_with_it({GONE: {"name": "Wikivoyage", "state": "taken", "sentences": 1},
                                     "storybooks": {"name": "African Storybook", "state": "taken", "sentences": 0}})
        st = wordspage.corpus_state("es", "en")
        self.assertTrue(st["changed"], "its collections changed: the page offers to get the sentences again")
        self.assertEqual([x["key"] for x in st["collections"]], ["storybooks"])
        self.assertNotRegex(json.dumps(st), NAMES)

    def test_a_corpus_whose_collections_are_all_offered_has_not_changed(self):
        self.corpus("es", "en", [("El horno está caliente ahora.", "The oven is hot now.")], solos=[])
        c = sqlite3.connect(corpus.path_for("es", "en"))
        c.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('outside', ?)",
                  (json.dumps({"storybooks": {"name": "African Storybook", "state": "taken"},
                               "commonvoice": {"name": "Mozilla Common Voice", "state": "left out by you"}}),))
        c.commit()
        c.close()
        st = wordspage.corpus_state("es", "en")
        self.assertFalse(st["changed"])
        self.assertEqual([x["key"] for x in st["collections"]], ["commonvoice", "storybooks"])


class NeverNamed(unittest.TestCase):
    def test_no_page_sheet_licences_page_or_guide_names_one(self):
        # what the pages, the sheets and the licences page are made of, and the guide (its source and its site)
        roots = [ROOT / "lib", ROOT / "html-guide" / "markdown", ROOT / "html-guide" / "site", ROOT / "serve.py"]
        hits = []
        for r in roots:
            files = [r] if r.is_file() else [p for p in r.rglob("*") if p.is_file() and p.suffix in
                                            (".py", ".js", ".html", ".css", ".md", ".json")]
            for p in files:
                text = p.read_text(encoding="utf-8", errors="replace")
                hits += ["%s: %s" % (p.relative_to(ROOT), m.group(0)) for m in NAMES.finditer(text)]
        self.assertEqual(hits, [])

    def test_the_licences_page_names_it_not(self):
        import notices
        self.assertNotRegex(notices.outside_collections(), NAMES)


if __name__ == "__main__":
    unittest.main()
