# SPDX-License-Identifier: GPL-3.0-or-later
"""THE OUTSIDE AI IS TOLD THE BOOK'S NAMES AND WHAT IS NOT A NAME (a0.8.7, TODOs/a0.8.7-reuse-2/REPORT.md 3.2).

    python3 -m unittest tests.test_gloss_names_block

One writer, lib/glossjob.py names_block, from the list Parseh's own glossing keeps in glossing.json
(glossjob._names_current): each name with its spelling, and a line for the words the person took off the list.
- the gloss request for an outside LLM (glossregion.book_prompt / video_prompt, and so the skill's request) carries it;
- the review folder's REVIEW.md (glossreview._review_md) carries the same lines, the words that are not names
  included (it listed the names only);
- a text with no list adds nothing: the request byte-equal to one made with no record at all;
- books and videos alike, every fixture language;
- the skills parseh-gloss and parseh-review say what to do with it.
Driven first on names-fa, as the evaluation drove it: {names: [سارا, باران], by_hand: {سارا: Sara}, not_names: [باران]}.
"""
import io
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_glossregion as T                        # noqa: E402
import glossjob                                     # noqa: E402
import glossregion as GR                            # noqa: E402
import glossreview                                  # noqa: E402

NAMES = {"names": ["سارا", "باران"], "by_hand": {"سارا": "Sara"}, "not_names": ["باران"]}
NAMES_FA = os.path.join(T.FIX, "books", "persian", "names-fa", "book.json")


def keep(where, names):
    path = os.path.join(where, glossjob.RECORD)
    doc = glossjob.read_record(where)
    doc["names"] = names
    with io.open(path, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False)


class NamesBlock(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.td = td.name

    def test_names_fa_book_request(self):
        b = T.Book(self, NAMES_FA)
        before = b.prompt(0, 5)["prompt"]
        self.assertNotIn("## The names of this book", before)
        keep(b.d, NAMES)
        r = b.prompt(0, 5)
        p = r["prompt"]
        self.assertIn("## The names of this book", p)
        self.assertIn("- سارا = Sara", p)
        self.assertIn("Not names in this book (the person took them off the list): باران.", p)
        self.assertNotIn("- باران", p)
        self.assertIn("gloss a word listed as not a name as an ordinary word", p)
        # the skill's short request carries the same data
        self.assertIn("Not names in this book", (r.get("skill") or {}).get("request") or json.dumps(r.get("skill")),
                      r.get("skill"))

    def test_names_fa_review_folder(self):
        b = T.Book(self, NAMES_FA)
        keep(b.d, NAMES)
        names = glossjob._names_current(glossjob.read_record(b.d).get("names"))
        md = glossreview._review_md("book", b.d, "fa", "en", None, names, 3)
        self.assertIn("## The names of this book\n", md)
        self.assertIn("- سارا = Sara\n", md)
        self.assertIn("Not names in this book (the person took them off the list): باران.", md)
        # the same lines as the request's
        block = "\n".join(glossjob.names_block(names, "book", "English"))
        self.assertIn(block, md)
        self.assertIn(block, b.prompt(0, 5)["prompt"])

    def test_no_list_adds_nothing(self):
        self.assertEqual(glossjob.names_block(glossjob._names_current(None), "book", "English"), [])
        self.assertEqual(glossjob.names_block({"names": [], "book_names": {}}, "video", "English"), [])
        for bj in T.BOOKS:
            with self.subTest(os.path.relpath(os.path.dirname(bj), T.FIX)):
                b = T.Book(self, bj)
                p0 = b.prompt()["prompt"]
                keep(b.d, {})                    # a record with an empty list
                self.assertEqual(b.prompt()["prompt"], p0)
                self.assertNotIn("## The names of this", p0)
        md = glossreview._review_md("book", self.td, "fa", "en", None, {"names": [], "book_names": {}}, 1)
        self.assertIn("No names are kept for this book.", md)

    def test_every_video(self):
        for vj in T.VIDEOS:
            with self.subTest(os.path.relpath(os.path.dirname(vj), T.FIX)):
                v = T.Video(self, vj)
                p0 = v.prompt()["prompt"]
                self.assertNotIn("## The names of this video", p0)
                keep(v.d, {"v": glossjob.NAMES_V, "names": ["Maria"], "book_names": {"Maria": "Maria"},
                           "not_names": ["Rosa"]})
                p = v.prompt()["prompt"]
                self.assertIn("## The names of this video", p)
                self.assertIn("- Maria = Maria", p)
                self.assertIn("Not names in this video (the person took them off the list): Rosa.", p)

    def test_every_book(self):
        for bj in T.BOOKS:
            with self.subTest(os.path.relpath(os.path.dirname(bj), T.FIX)):
                b = T.Book(self, bj)
                keep(b.d, {"by_hand": {"Maria": "Maria"}, "not_names": ["Rosa"]})
                p = b.prompt()["prompt"]
                self.assertIn("## The names of this book", p)
                self.assertIn("Not names in this book (the person took them off the list): Rosa.", p)

    def test_the_skills_say_what_to_do(self):
        import skills
        g = skills.build("parseh-gloss").files["SKILL.md"]
        self.assertIn("gloss a word it lists as not a name as an ordinary word", g)
        r = skills.build("parseh-review").files["SKILL.md"]
        self.assertIn("a word it lists as not a name is glossed as an ordinary word", r)


if __name__ == "__main__":
    unittest.main()
