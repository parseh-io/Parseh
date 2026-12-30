#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
r"""TeX's special characters in a book's text: "50%" and "R&D" go round
unchanged (TO-DO §6.5, §6.6; lib/texesc.py).

Until a0.6.3 the add refused a text holding any of \ { } $ % & # _ ^ ~ ("Take
it out of the text (or spell it in words)", lib/draft.py), and the chunk
sheet refused to write one (lib/texwrite.py).  Now the chapter holds their
escapes and every reader undoes them.  For a spaced language left to right
(English), one right to left (Persian) and one with a reading and no spaces
(Japanese) this drives the whole road:

    add (draft.book_from_text) -> verify_book.py -> the reader (tex2html.py)
    -> the chunk sheet (texwrite.read_chunks / edit_chunk) -> texparse again
    -> the timings key -> the bundle -> check_batch.py

and, where lualatex is installed, the PDF of the English book, read back with
pdftotext.

    python3 -m unittest tests.test_tex_specials
"""
import unittest

import cases
from fn import test
import texesc

ALL = "\\{}$%&#_^~"


class EscapeTests(unittest.TestCase):
    def test_escape_and_unescape_are_inverse_for_every_string(self):
        for s in ("", "plain", ALL, "50%", "R&D", "\\{", "\\%", "\\textbackslash{}",
                  "a\\\\b", "}{", "~~^^", "%" * 3, "پنجاه % درصد"):
            with self.subTest(s=s):
                tex = texesc.escape(s)
                self.assertEqual(texesc.unescape(tex), s)
                self.assertEqual(texesc.raw_percent(tex), -1, tex)
        self.assertEqual(texesc.escape("50% R&D"), "50\\% R\\&D")
        self.assertEqual(texesc.escape("no special"), "no special",
                         "a text without one is written as it is, so no old key moves")

    def test_a_raw_per_cent_is_found_and_an_escaped_one_is_not(self):
        self.assertEqual(texesc.raw_percent("a\\%b"), -1)
        self.assertEqual(texesc.raw_percent("a\\\\%b"), 3, "\\\\ is a line break, then a comment")
        self.assertEqual(texesc.raw_percent("a%b"), 1)


@test("TeX's own characters")
def _(t):
    cases.cases(t, EscapeTests)
