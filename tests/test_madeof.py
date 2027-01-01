# SPDX-License-Identifier: GPL-3.0-or-later
"""What a practice pack and a dictionary were made with (a0.8.11, lib/madeof.py; docs/words.md "What a pack was made with").

    python3 -m unittest tests.test_madeof

- every file of Parseh's own data a build reads is counted by a part, or named here with why it is not (so a table added
  to the build cannot be forgotten);
- a part that changes makes the pack of THAT language behind, and the page names it; a note, another language's file, a
  pack without the stamp do not;
- a rule switched in the builder counts; a dictionary of Wiktionary or of the language's own is older by its own parts.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
from test_wordpack import Tree                     # noqa: E402
import langstamp                                   # noqa: E402
import lookuppage                                  # noqa: E402
import madeof                                      # noqa: E402
import owndict                                     # noqa: E402
import wordjobs                                    # noqa: E402
import wordpack                                    # noqa: E402
import words_compound_fixture as F                 # noqa: E402

LIB = os.path.join(os.path.dirname(HERE), "lib")
# what a build opens and no part counts, and why
NOT_COUNTED = {
    "languages.json": "names, labels and how a language is written: the whole toolbox's",
    "names.json": "how the glosses name grammar (lib/glossendings.py, read as it is loaded): nothing of it is in a pack",
    "speechmodels.json": "the voices' and the recognisers' list: read as its module is loaded",
}


class EveryFileIsCounted(unittest.TestCase):
    def opened(self, code):
        """The data files of lib/ a build of the fixture's pair opens, in a program of its own (nothing read before)."""
        p = subprocess.run([sys.executable, os.path.abspath(__file__), "--opened", code], capture_output=True, text=True,
                           cwd=HERE, timeout=300)
        self.assertEqual(p.returncode, 0, p.stderr[-2000:])
        return json.loads(p.stdout.strip().splitlines()[-1])

    def test_no_file_a_build_reads_is_forgotten(self):
        counted = {e for ends in madeof.PACK_FILES.values() for e in ends}
        counted |= {"letters.json", "concepts.json", "words-blocked.json"}
        for code in ("fa", "de", "hi"):
            names = self.opened(code)
            self.assertIn("%s.lookup.json" % code, names, "the trace sees what the build opens")
            for n in names:
                end = n.split(".", 1)[1] if re.match(r"[a-z]{2,3}\.", n) else n
                self.assertTrue(end in counted or end in NOT_COUNTED,
                                "%s: a build reads lib's %s and no part of lib/madeof.py counts it: add it to PACK_FILES, "
                                "or here with why not" % (code, n))


class Stamped(Tree):
    """lib/lang copied to the test's folder, where a file may be edited."""

    def setUp(self):
        super().setUp()
        self.lang = tempfile.mkdtemp(dir=self.tmp.name)
        for n in os.listdir(langstamp.LANG_DIR):
            if n.split(".")[0] in ("fa", "tr", "en", "it"):
                shutil.copy(os.path.join(langstamp.LANG_DIR, n), self.lang)
        p = mock.patch.object(langstamp, "LANG_DIR", self.lang)
        p.start()
        self.addCleanup(p.stop)

    def edit(self, name, f):
        path = os.path.join(self.lang, name)
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(f(text))

    def pack(self):
        fx = F.FIXTURES["fa"]
        self.gloss = fx["GLOSS"]
        self.corpus("fa", self.gloss, F.rows(fx))
        self.dictionary("fa", F.entries(fx), meta={"senses_lang": fx.get("SENSES", "en")})
        self.build("fa", self.gloss).close()

    def state(self):
        s = wordjobs.pack_state("fa", self.gloss)
        return s["state"], s["why"]


class APackSaysItself(Stamped):
    def test_behind_by_what_its_files_say(self):
        self.pack()
        self.assertEqual(self.state(), ("current", ""))
        self.edit("fa.spoken.words.tsv", lambda s: s + "# a note\n")
        self.edit("tr.lookup.json", lambda s: json.dumps(dict(json.loads(s), another=1)))
        self.assertEqual(self.state(), ("current", ""), "a note, or another language's file, changes nothing")
        self.edit("fa.spoken.words.tsv", lambda s: s + "سلامم\tسلام\n")
        self.assertEqual(self.state(), ("behind", "the tables of everyday speech changed in Parseh after the pack was "
                                                  "built (Persian)"))
        self.edit("fa.ipa.json", lambda s: json.dumps(dict(json.loads(s), another=1)))
        self.assertIn("the tables of everyday speech and the pronunciation rules changed", self.state()[1])
        wordpack.build("fa", self.gloss, say=lambda *_a: None)
        self.assertEqual(self.state(), ("current", ""), "built again: current")

    def test_a_rule_of_the_builder_counts(self):
        self.pack()
        with mock.patch.object(wordpack, "RULE_NEVER_BEFORE", True, create=True):
            self.assertIn("the rules a practice pack is made by", self.state()[1])
        with mock.patch.object(wordpack, "ALIGN_MIN_FREE_MB", 7):
            self.assertEqual(self.state()[0], "current", "the memory a build asks for is no rule of what it writes")

    def test_a_rule_that_cannot_change_a_pack_is_not_asked_of_it(self):
        import writtensource
        has = {"fa": "a file"}
        with mock.patch.object(writtensource, "path_for", lambda code, gloss: has.get(code)):
            was = {c: json.dumps(madeof.pack(c)) for c in ("fa", "it")}
            for rule in ("RULE_SPOKEN_NEW", "RULE_WRITTEN_NEW"):
                with mock.patch.object(wordpack, rule, True, create=True):
                    self.assertEqual([c for c in was if madeof.changed(was[c], madeof.pack(c))], ["fa"],
                                     "%s: Italian has no tables of everyday speech and no written entries" % rule)
            has.clear()
            self.assertEqual(madeof.changed(was["fa"], madeof.pack("fa")), [], "a written file gone is said by itself")

    def test_a_pack_made_before_the_stamp_is_not_called_behind(self):
        self.pack()
        import sqlite3
        c = sqlite3.connect(wordpack.path_for("fa", self.gloss))
        c.execute("DELETE FROM meta WHERE key = 'made_of'")
        c.commit()
        c.close()
        self.edit("fa.lookup.json", lambda s: json.dumps(dict(json.loads(s), another=1)))
        self.assertEqual(self.state(), ("current", ""))


class ADictionarySaysItself(Stamped):
    def test_wiktionarys(self):
        import lookup
        import getdict
        self.dictionary("fa", [(1, "خانه", "noun", "house", [])], meta={"rules": str(getdict.rules_for("fa"))})
        self.assertEqual(lookuppage.older("fa"), "", "made before the stamp: as before")
        self.stamp(lookup.path_for("fa"), madeof.dictionary("fa"))
        self.assertEqual(lookuppage.older("fa"), "")
        self.edit("fa.lookup.json", lambda s: json.dumps(dict(json.loads(s), another=1)))
        self.assertEqual(lookuppage.older("fa"), "", "the lookup rules are read when a word is looked up: no rebuild")
        self.edit("fa.ipa.json", lambda s: json.dumps(dict(json.loads(s), another=1)))
        self.assertEqual(lookuppage.older("fa"), "rules")

    def stamp(self, path, made):
        import sqlite3
        c = sqlite3.connect(path)
        c.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('made_of', ?)", (json.dumps(made),))
        c.commit()
        c.close()

    def test_a_language_s_own(self):
        code, x = owndict.declared("fa.wiktionary")
        recipe = owndict.recipe_of(code, x)
        self.assertEqual(recipe, "fa.ownwiki.json")
        was = json.dumps(madeof.own(code, recipe))
        self.assertEqual(madeof.changed(was, madeof.own(code, recipe)), [])
        self.edit(recipe, lambda s: json.dumps(dict(json.loads(s), another=1)))
        self.assertEqual(madeof.changed(was, madeof.own(code, recipe)), ["recipe"])


def _opened(code):
    seen = set()

    def hook(ev, a):
        if ev == "open" and isinstance(a[0], str) and a[0].startswith(LIB + os.sep) and a[0].endswith((".json", ".tsv")):
            seen.add(os.path.basename(a[0]))
    sys.addaudithook(hook)
    from test_words_compound_sentence import CompoundInASentence
    t = CompoundInASentence("check")
    t.setUp()
    try:
        t.built(code)[1].close()
    finally:
        t.doCleanups()
        t.tearDown()
    print(json.dumps(sorted(seen)))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--opened"]:
        _opened(sys.argv[2])
    else:
        unittest.main()
