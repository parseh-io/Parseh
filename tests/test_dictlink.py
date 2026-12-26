# SPDX-License-Identifier: GPL-3.0-or-later
"""A WORD OF A TEXT, OPENED IN THE DICTIONARY DOOR (a0.8.7, the owner 2026-12-26; lib/dictlink.js).

    python3 -m unittest tests.test_dictlink

The address the control opens, exact: /dictionary/<code>/?q=<the word as the text writes it>&s=<its sentence>&at=<the
word's first character in s, in Unicode code points>.  lib/dictlink.js's seek and href are run in
deno, taken out of the file as they stand in it, and each address is read back here and held to Python's own count
of code points (a Python str is indexed by code points): a sentence with the word twice (the second one asked), a
Persian word with a zero-width non-joiner, an emoji before the word, a sentence longer than 600 code points (cut
around the word), a word the sentence does not hold (no `at`), and an Arabic word.  Then the panels: the reader's
and the player's dictionary rows and the Words door's cloud make the control through that one piece of code.
Skipped where deno is not on PATH.
"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from urllib.parse import parse_qs, urlsplit, unquote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _src(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def _piece():
    """The address's code as lib/dictlink.js has it: from `var DICTLINK_MAX` to the control's words."""
    s = _src("lib/dictlink.js")
    a, b = s.find("var DICTLINK_MAX"), s.find("var DL_TEXT")
    if a < 0 or b < a:
        raise AssertionError("lib/dictlink.js has no address (var DICTLINK_MAX … var DL_TEXT)")
    return s[a:b]


def run(cases):
    """[(o for dlHref, or ['seek', s, parts, from])] -> what deno answers, one per case."""
    deno = shutil.which("deno")
    if not deno:
        raise unittest.SkipTest("deno is not on PATH")
    code = _piece() + "\nconst cases = " + json.dumps(cases, ensure_ascii=False) + ";\n" + \
        "console.log(JSON.stringify(cases.map(c => Array.isArray(c) ? dlSeek(c[1], c[2], c[3]) : dlHref(c))));\n"
    d = tempfile.mkdtemp(prefix="parseh-dictlink-")
    try:
        p = os.path.join(d, "t.js")
        with open(p, "w", encoding="utf-8") as f:
            f.write(code)
        out = subprocess.run([deno, "run", "--quiet", p], capture_output=True, text=True, timeout=120,
                             env=dict(os.environ, NO_COLOR="1"))
    finally:
        shutil.rmtree(d, True)
    if out.returncode:
        raise AssertionError(out.stderr)
    return json.loads(out.stdout)


def read(href):
    u = urlsplit(href)
    q = parse_qs(u.query, keep_blank_values=True)
    return unquote(u.path), {k: v[0] for k, v in q.items()}


def u16(s, i):
    """A Python (code point) index as the page's UTF-16 one."""
    return len(s[:i].encode("utf-16-le")) // 2


class TheAddress(unittest.TestCase):
    def test_the_word_twice_the_second_asked(self):
        s = "من کتاب را دیدم و کتاب را خواندم"
        second = s.index("کتاب", s.index("کتاب") + 1)
        words = s.split(" ")
        seek, href = run([["seek", s, words, 0],
                          {"code": "fa", "word": "کتاب", "sentence": s, "at": u16(s, second)}])
        self.assertEqual(seek[5], u16(s, second), "the sixth word found where it stands, not at the first کتاب")
        path, q = read(href)
        self.assertEqual(path, "/dictionary/fa/")
        self.assertEqual(q, {"q": "کتاب", "s": s, "at": str(second)})

    def test_a_persian_word_with_a_zwnj(self):
        s = "این کتاب\u200cها را می\u200cخوانم"
        w = "می\u200cخوانم"
        at = s.index(w)
        (href,) = run([{"code": "fa", "word": w, "sentence": s, "at": u16(s, at)}])
        path, q = read(href)
        self.assertEqual(q["q"], w, "the word as written, its ZWNJ kept")
        self.assertEqual(q["s"], s)
        self.assertEqual(int(q["at"]), at)
        self.assertEqual(q["s"][int(q["at"]):int(q["at"]) + len(w)], w)

    def test_an_emoji_before_the_word_is_one_code_point(self):
        s = "\U0001F600 I read books here"
        at = s.index("books")
        self.assertNotEqual(u16(s, at), at, "the emoji is two UTF-16 units")
        (href,) = run([{"code": "en", "word": "books", "sentence": s, "at": u16(s, at)}])
        _, q = read(href)
        self.assertEqual(q, {"q": "books", "s": s, "at": str(at)})
        self.assertEqual(at, 9, "😀, a space, I, a space, read, a space: nine code points before it")

    def test_a_long_sentence_is_cut_around_the_word(self):
        left = " ".join("alpha%d" % i for i in range(120))
        right = " ".join("omega%d" % i for i in range(120))
        s = left + " target " + right
        at = s.index(" target ") + 1
        (href,) = run([{"code": "en", "word": "target", "sentence": s, "at": u16(s, at)}])
        _, q = read(href)
        self.assertLessEqual(len(q["s"]), 600)
        self.assertEqual(q["s"][int(q["at"]):int(q["at"]) + 6], "target")
        self.assertIn(q["s"], s, "a piece of the sentence, as it is")
        self.assertFalse(q["s"].startswith(" ") or q["s"].endswith(" "))
        self.assertTrue(s.startswith(q["s"].split(" ")[0], s.index(q["s"])), "cut at a space, never into a word")

    def test_a_word_the_sentence_does_not_hold_goes_without_at(self):
        (href,) = run([{"code": "it", "word": "casa", "sentence": "Una frase senza la parola.", "at": -1}])
        _, q = read(href)
        self.assertEqual(q, {"q": "casa", "s": "Una frase senza la parola."})

    def test_punctuation_at_the_ends_is_not_the_word(self):
        s = "«سلام، دوست من»"
        (href,) = run([{"code": "fa", "word": "سلام،", "sentence": s, "at": u16(s, 1)},
                       ][:1])
        _, q = read(href)
        self.assertEqual(q, {"q": "سلام", "s": s, "at": "1"}, "the comma left out, the word where it stands")

    def test_arabic_right_to_left(self):
        s = "ذهب الولد إلى المدرسة"
        at = s.index("المدرسة")
        (href,) = run([{"code": "ar", "word": "المدرسة", "sentence": s, "at": u16(s, at)}])
        path, q = read(href)
        self.assertEqual(path, "/dictionary/ar/")
        self.assertEqual(q, {"q": "المدرسة", "s": s, "at": str(at)})

    def test_a_text_in_a_variety_says_it_and_one_without_does_not(self):
        s = "انا عايز اروح البيت"
        at = s.index("البيت")
        egy, msa = run([{"code": "ar", "word": "البيت", "sentence": s, "at": u16(s, at), "variety": "egy"},
                        {"code": "ar", "word": "البيت", "sentence": s, "at": u16(s, at), "variety": ""}])
        self.assertEqual(read(egy), ("/dictionary/ar/", {"q": "البيت", "s": s, "at": str(at), "variety": "egy"}),
                         "the language's page, the variety its own parameter")
        self.assertEqual(read(msa), ("/dictionary/ar/", {"q": "البيت", "s": s, "at": str(at)}), "no variety: none said")


class ThePanels(unittest.TestCase):
    """Every panel makes the control through lib/dictlink.js's one piece, never a copy of its own."""

    def test_every_page_with_a_panel_has_the_piece(self):
        # the readers and the player through lib/parseh.js, which loads it beside itself; the study page by name
        self.assertIn("'dictlink.js'", _src("lib/parseh.js"))
        self.assertIn('<script src="/lib/dictlink.js"></script>', _src("lib/wordspage.py"))
        self.assertIn('"/lib/dictlink.js"', _src("lib/offline.py"), "kept for a page read offline")
        self.assertIn('"/lib/dictlink.js"', _src("serve.py"), "among the files the server gives")

    def test_both_readers_hand_the_text_s_variety(self):
        for p in ("lib/tex2html.py", "youtube/lib/player.js"):
            with open(os.path.join(ROOT, p), encoding="utf-8") as f:
                self.assertIn("variety: (j.corpus_variety || {}).key", f.read(), p)

    def test_the_reader_the_player_and_the_words_door(self):
        for rel in ("lib/tex2html.py", "youtube/lib/player.js", "lib/words.js", "lib/wordsafter.js"):
            src = _src(rel)
            self.assertIn("window.ParsehDictLink", src, rel + " makes the control through window.ParsehDictLink")
            self.assertNotIn("/dictionary/' + ", src, rel + " builds no address itself")

    def test_the_control_says_what_it_does(self):
        self.assertIn("var DL_TEXT = 'Open in the Dictionary';", _src("lib/dictlink.js"))


if __name__ == "__main__":
    unittest.main()
