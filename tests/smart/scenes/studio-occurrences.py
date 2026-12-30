# SPDX-License-Identifier: GPL-3.0-or-later
"""Documents in which one word stands in several places (page/studio-occurrences.mjs): two languages' starters, and exercises drawn in
an order that is not the order they are written in."""
import os
import re

from scene import scene


def of(name, markdown, where=""):
    @scene("studio/occurrences: " + name)
    def at(s):
        os.environ["PATH"] = ""
        s.door()
        s.note("source", markdown())
        s.note("doc", s.doors.post("/studio/api/docs", {"markdown": s.notes["source"]}).json["meta"]["id"])
        s.opens("/studio/doc/%s%s" % (s.notes["doc"], where))


def starter(code):
    def text():
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "markdown", "exlex", "starters", code + ".md"), encoding="utf-8") as f:
            return re.sub(r"^@\[[^\n]*\]\(https?://(?:www\.)?youtu[^\n]*\n", "", f.read(), flags=re.M)       # its video would be asked of YouTube
    return text


def persian(*lines):
    return lambda: "\n".join(["---", "title: Drawn in another order", "lang: en", "target: fa", "---", "", *lines, ""])


of("the French starter", starter("fr"))
of("the Persian starter, in the editor", starter("fa"), "/edit")
of("a matching exercise", persian(":::exercise match-translations", "prompt: Match the words.", "- دفتر => کتاب", "- کتاب => book", "- قلم => pen", ":::"))
of("an explanation above its rows, in the editor", persian(":::exercise single-choice", "prompt: Which one is the book?", "explanation-correct: کتاب is the book.",
                                                          "- [x] کتاب", "- [ ] دفتر", ":::"), "/edit")
of("a block in an explanation and in a row, in the editor", persian(":::exercise single-choice", "prompt: Which one?", "explanation-correct: It is [کتاب!]{tl} here.",
                                                                  "- [x] [کتاب!]{tl}", "- [ ] [دفتر!]{tl}", ":::"), "/edit")
