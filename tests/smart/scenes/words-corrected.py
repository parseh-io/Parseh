# SPDX-License-Identifier: GPL-3.0-or-later
"""A deck whose `acciuga` is taught as "earth" (tests/smart/fn/words-corrected.py's words), before an AI assistant reads it
and after: on a computer, in the app, and in Persian, whose words are written from right to left."""
import json

import scene as sc
from scene import scene

FISH = {"it": ("acciuga", "anchovy", "L'acciuga vive nel mare freddo.", "The anchovy lives in the cold sea."),
        "fa": ("ماهی", "fish", "ماهی در آب سرد زندگی می‌کند.", "The fish lives in cold water.")}


def at(name, path, app=False, answered=False, code="it"):
    @scene("words-corrected/" + name, shelf="words")
    def _(s):
        import glossreview
        import wordpack
        import words_fixture as F
        sc.LOADED["words"].stand(s, app)
        glossreview.STORE = str(s.tree / "review")
        w, gloss, src, dst = FISH[code]
        pack = wordpack.path_for(code, "en")
        word = F.W(w, 300, [("earth", "earth", 2)], pos="noun", gloss=gloss, sents=[F.S(src, dst, w, "earth", "")])
        if code == "it":
            F.italian(pack, [word]).close()
        else:
            F.make(pack, code, "en", [word, F.W("کتاب", 310, [("book", "book", 9)], pos="noun", gloss="book")]).close()
        if app:
            sc.LOADED["glosses-pages"].partners([{"name": "Study computer", "can": True}])
        if answered:
            answer(s)
        s.opens(path)

    def answer(_s):
        import glossreview
        import wordfixes
        w, gloss = FISH[code][:2]
        if app:
            wordfixes.save(code, "en", [{"key": w, "trans": "earth", "head": w, "was": "earth", "now": gloss, "outcome": "changed", "by": "assistant"}])
            return
        pair = code + "-en"
        if not glossreview._read_state("deck", pair).get("asked"):
            glossreview.prepare("deck", pair, share=1)
        with open(glossreview._answers_path("deck", pair), "w", encoding="utf-8") as f:
            f.write(json.dumps({"id": "r1", "fa": w, "en": gloss, "class": "choice", "why": "It is a fish."}) + "\n")
        if answered:
            glossreview.take("deck", pair)
    _.later("the assistant answers")(answer)


WORD = {"it": "/words/it-en/word/acciuga", "fa": "/words/fa-en/word/%D9%85%D8%A7%D9%87%DB%8C"}
at("the pair", "/words/it-en/")
at("app/the pair", "/words/it-en/", app=True)
for c in ("it", "fa"):
    at("the word, " + c, WORD[c], answered=True, code=c)
    at("app/the word, " + c, WORD[c], app=True, answered=True, code=c)
