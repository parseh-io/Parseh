# SPDX-License-Identifier: GPL-3.0-or-later
"""A book as an outline: chapters, sections, paragraphs folded away.  The shelf `outline` (made from mini-en, all built):
  outline-en   three chapters that ALL have the labels 1.1 1.2 2.1 2.2 (tests/outline_harness.py), the first two named, with sections
  fold-en      one chapter, «Water & Waste», its first paragraph folded away, its second opening the section «The Spillway»
  split-en     a paragraph written in two files, folded: its second half comes in a part of its own
  aside-en     a file that is no chapter between two halves of a folded run"""
import contextlib
import io
import json

from scene import LOADED, scene, shelf

LINE = "\\parnum{%s}\n\\begin{frank}\n\\ch{}{and went home.}{ən wɛnt hoʊm}{}{and went home.}\n\\end{frank}\n\\parend\n"
ASIDE = ("\\parstart{9.1}{The names in this book}\n\\parnum{9.1}\n\\begin{frank}\n"
         "\\ch{}{The names in this book}{ðə neɪmz}{}{the names in this book}\n\\end{frank}\n\\parend\n")


def also(d, *names):
    once = LOADED["reader-shelf"].once
    m = d / "main.tex"
    m.write_text(once(m.read_text(encoding="utf-8"), "\\input{ch1.tex}", "\n".join("\\input{%s}" % n for n in ("ch1.tex",) + names)), encoding="utf-8")


def folded(d):
    import reading
    import structure
    structure.set_chapter_name(str(d), 1, "Water & Waste")
    structure.set_section(str(d), 1, 2, "The Spillway")
    reading.collapse(str(d), "1:1", "1:1", True)


def split(d):
    (d / "ch1b.tex").write_text(LINE % "2.3", encoding="utf-8")
    also(d, "ch1b.tex")
    (d / "reading.json").write_text(json.dumps({"free": [], "collapsed": [["1:2", "1:2"]]}), encoding="utf-8")


def aside(d):
    (d / "characters.tex").write_text(ASIDE, encoding="utf-8")
    (d / "ch1b.tex").write_text(LINE % "3.1", encoding="utf-8")
    also(d, "characters.tex", "ch1b.tex")
    (d / "reading.json").write_text(json.dumps({"free": [], "collapsed": [["1:1", "1:3"]]}), encoding="utf-8")


@shelf("outline")
def tree(tree):
    import mobile_harness
    import outline_harness
    (tree / "root/books/english").mkdir(parents=True)
    with contextlib.redirect_stdout(io.StringIO()):
        mobile_harness.built_reader(outline_harness.make_book(tree / "root/books/english/outline-en"))
        for slug, change in (("fold-en", folded), ("split-en", split), ("aside-en", aside)):
            LOADED["reader-shelf"].edited(tree, "english", slug, "mini-en", change)


def book(slug):
    @scene("reader/" + slug, shelf="outline")
    def _(s):
        s.door()
        LOADED["reader-shelf"].built_here()
        s.note("book", str(s.tree / "root/books/english" / slug))
        s.opens("/books/english/%s/reader/" % slug)
    return _


for _slug in ("outline-en", "fold-en", "split-en", "aside-en"):
    book(_slug)
