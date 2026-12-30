# SPDX-License-Identifier: GPL-3.0-or-later
"""CHOOSING A PAIR, AND A PAIR'S TOPICS: tests/words_pair_harness.py's tree -- an English book glossed in English, what an older Parseh left in
words/en-en and words/xx-en, a Spanish pack of nine topics whose largest is a religion."""
import json

import scene as sc
from scene import scene, shelf


@shelf("words-pair")
def tree(tree):
    import words_harness
    import words_pair_harness as H
    words_harness.point(tree)
    H.build(tree)


def at(name, path, app=False, set_up=None):
    def go(s):
        sc.LOADED["words"].stand(s, app)
        import books
        whole = books.all_books
        books.all_books = lambda root=str(s.tree / "root" / "books"), language=None: whole(root, language)
        sc.LOADED["words"].later("en-en")(lambda: [sorted(p.name for p in (s.tree / "words" / "en-en").iterdir()), json.loads((s.tree / "words" / "en-en" / "pair.json").read_text())])
        (set_up or (lambda s: None))(s)
        s.opens(path)
    scene("words-pair/" + name, shelf="words-pair")(go)


def broken(s):
    """The pair's state cannot be read: the door says so in words."""
    import wordspage

    def state(*_a, **_k):
        raise wordspage.PageError("the state could not be read")
    wordspage.state = state


at("door", "/words/?all")
at("app/door", "/words/?all", True)
for a in ("en-en/", "en-en/study", "xx-en/"):
    at(a.rstrip("/"), "/words/" + a)
at("German", "/words/de-en/")
at("topics", "/words/es-en/")
at("app/topics", "/words/es-en/", True)
at("state fails", "/words/en-it/", set_up=broken)
