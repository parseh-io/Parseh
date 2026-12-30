# SPDX-License-Identifier: GPL-3.0-or-later
"""GERMAN'S LEVELS: tests/words_levels_harness.py's pack (two levels large enough for a CEFR list to name, a thin third) and a frequency list of six
words at its own address."""
import hashlib

import scene as sc
from scene import scene, shelf


@shelf("words-levels")
def tree(tree):
    import words_harness
    import words_levels_harness as H
    words_harness.point(tree)
    H.build(tree)


def at(name, path, app=False):
    def go(s):
        import getfreq
        import words_levels_harness as H
        sc.LOADED["words"].stand(s, app)
        body = H.FREQ.encode()
        getfreq.FILES = dict(getfreq.FILES, de=("de/de_50k.txt", len(body), hashlib.sha256(body).hexdigest(), 6, 40))
        s.web(("^" + getfreq.BASE.replace(".", r"\.") + "de/", body, 1))
        sc.LOADED["words"].later("the lists")(lambda: {k: p.read_text(encoding="utf-8") if p.is_file() else None
                                      for k, p in (("cefr", s.tree / "corpus" / "de.cefr.txt"), ("freq", s.tree / "corpus" / "de.freq.txt"))})
        s.opens(path)
    scene("words-levels/" + name, shelf="words-levels")(go)


at("pair", "/words/de-en/")
at("app/pair", "/words/de-en/", True)
