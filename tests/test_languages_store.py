# SPDX-License-Identifier: GPL-3.0-or-later
"""THE LANGUAGES A PERSON ADDS LIVE IN config/, BESIDE PARSEH'S OWN.

    python3 -m unittest tests/test_languages_store.py

lib/languages.json ships with Parseh and an update replaces it, so a row
lib/newlang.py spliced into it was a language the next update took away.
The registry now has two halves: Parseh's own table, and
config/languages.json for the languages added on one machine, read after it
(lib/languages.py, read_rows).  What is held here:

- the second half is read, marked as the person's, and loses to Parseh's own
  row for a code both hold; a folder somebody already has leaves it out; a
  store or a row that cannot be read stops nothing else;
- `_shipped` in lib/languages.json names every row that is Parseh's, and a
  row it does not name is moved to config/ -- once, the shipped rows coming
  out byte for byte, never in a git checkout unless asked, never over a
  store that could not be read, and never when the two copies differ;
- newlang.py writes a new language to config/ (its .tex and .md still to
  lib/lang/ and docs/lang/), with Anki ids from the personal part of the
  grid; --shipped writes Parseh's own table and its `_shipped` instead;
- the book preamble's Lua reads both halves by the same rule, and both halves
  are in both of build.sh's keys.

NOTHING HERE WRITES config/, lib/ OR docs/ OF THE CHECKOUT.  Every test works
on a temporary tree -- lib/languages.json copied into it, config/ beside it --
and newlang.py's paths are pointed there for as long as a test runs.
"""
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
LIB = os.path.join(ROOT, "lib")
import languages                                               # noqa: E402
import newlang                                                 # noqa: E402
import sandbox                                                 # noqa: E402  (where a data place is: P5)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


SHIPPED_TEXT = read(os.path.join(LIB, "languages.json"))
SHIPPED = json.loads(SHIPPED_TEXT)
CODES = [c for c, d in SHIPPED.items() if not c.startswith("_") and isinstance(d, dict)]


def korean(code="ko", folder="korean", name="Korean", slot=1234):
    """A whole row for a language nobody ships, shaped as newlang writes one:
    Italian's row with its names, folder, script and ids changed."""
    row = json.loads(json.dumps(SHIPPED["it"]))
    row.update(name=name, native="한국어", folder=folder, tag=folder, iso3="kor",
               script="other", chars="\\uAC00-\\uD7AF")
    row["anki"] = {"field": name,
                   "vocab_model": newlang.ANKI_BASE + newlang.ANKI_STEP * slot + 1,
                   "opposites_model": newlang.ANKI_BASE + newlang.ANKI_STEP * slot + 2,
                   "vocab_name": "Frank " + name, "opposites_name": "Frank %s Opposites" % name}
    return row


class Tree(unittest.TestCase):
    """A temporary install: lib/languages.json as the checkout has it, and a
    config/ beside it that starts empty."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory(prefix="parseh-langstore-")
        self.tmp = self._td.name
        self.shipped = os.path.join(self.tmp, "lib", "languages.json")
        self.personal = os.path.join(self.tmp, "config", "languages.json")
        write(self.shipped, SHIPPED_TEXT)

    def tearDown(self):
        self._td.cleanup()

    def load(self):
        return languages._load(self.shipped, self.personal)

    def with_extra(self, *rows):
        """lib/languages.json with rows added the way an older newlang.py
        added them: spliced before the closing brace."""
        text = SHIPPED_TEXT
        for code, row in rows:
            text = newlang.insert_entry(text, code, row)
        write(self.shipped, text)
        return text


TEXLUA = shutil.which("texlua")


@unittest.skipUnless(TEXLUA, "texlua is not on this machine")
class Preamble(Tree):
    """The book preamble reads the registry itself, in Lua: it has to take in
    the second half by the rule the Python side follows."""

    def lua(self, lib, cwd):
        pre = read(os.path.join(LIB, "frank-preamble.tex"))
        m = re.search(r"\\directlua\{\n  frank_registry = nil\n(.*?)\n\}\n", pre, re.S)
        self.assertIsNotNone(m, "the registry's \\directlua block has moved")
        body = m.group(1).replace("\\FrankLib", lib)
        self.assertNotIn("\\", body)
        script = os.path.join(self.tmp, "reg.lua")
        write(script, "\n".join((
            'kpse.set_program_name("luatex")',
            'require("lualibs")',
            'tex = tex or {} ; tex.error = function(m) print("ERROR " .. m) end',
            'texio = texio or {} ; texio.write_nl = function(m) print("LOG " .. m) end',
            "frank_registry = nil", body,
            'print(frank_reg("ko", "tex", "babel"))',
            'print(frank_reg("ko", "name"))',
            'print(frank_reg("it", "name"))',
            'print(frank_reg("fa", "tex", "main_fallbacks"))')))
        r = subprocess.run([TEXLUA, script], cwd=cwd, capture_output=True, text=True,
                           timeout=120)
        return r.stdout.rstrip("\n").split("\n")

    def test_the_pdf_reads_both_halves(self):
        row = korean()
        row["tex"] = dict(row["tex"], babel="korean")
        languages.write_store({"ko": row, "it": korean("it", name="Not Italian")},
                              self.personal)
        book = os.path.join(self.tmp, "books", "korean", "mini-ko")
        os.makedirs(book)
        want = ["korean", "Korean", "Italian", "Noto Naskh Arabic"]
        # as a book has it -- \FrankLib is ../../../lib from the book's folder
        self.assertEqual(self.lua("../../../lib", book), want)
        # and as an absolute path
        self.assertEqual(self.lua(os.path.join(self.tmp, "lib"), self.tmp), want)

    def test_no_store_and_a_broken_one(self):
        book = os.path.join(self.tmp, "books", "x", "y")
        os.makedirs(book)
        self.assertEqual(self.lua("../../../lib", book), ["", "", "Italian", "Noto Naskh Arabic"])
        write(self.personal, "{not json")
        got = self.lua("../../../lib", book)
        self.assertTrue(got[0].startswith("LOG frank: ../../../config/languages.json is not "
                                          "JSON"), got)
        self.assertEqual(got[1:], ["", "", "Italian", "Noto Naskh Arabic"])


if __name__ == "__main__":
    unittest.main()
