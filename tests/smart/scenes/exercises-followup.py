# SPDX-License-Identifier: GPL-3.0-or-later
"""Follow-up questions (page/exercises-followup.mjs): on a document's page, in its editor, and in decks."""
import os

import scene as S
from scene import scene

D = S.LOADED["exercises-decks"]
K = lambda: S.LOADED["exercises-kinds"]                 # read after this file

BINARIO = "flashcard\ncard-type: vocab\ntarget: [binario]{tl}\nmeaning: platform"
WHERE = """single-choice
prompt: Where are the two speakers?
- [ ] at home
- [x] at the station
explanation-correct: Yes: the board says *binario*.
explanation-incorrect: Look at the sign again."""
DECIDE = """true-false
prompt: Decide.
- The train leaves at nine. => false
- The speakers are late. => true
explanation-correct: The announcement said eight."""
PLATFORM = "single-choice\nprompt: Which platform?\n- [x] the second\n- [ ] the first"


def chain(*steps, ends="explanation-correct: You followed all of it.\nexplanation-incorrect: Read the dialogue once more, slowly.\n",
          prompt="Read the short dialogue, then answer about it, one question at a time."):
    return ":::exercise follow-up\nprompt: " + prompt + "\n" + ends + "".join("::::exercise " + s + "\n::::\n" for s in steps) + ":::"


AFTER = ":::exercise single-choice\nprompt: An exercise of its own, after the chain.\n- [x] yes\n- [ ] no\n:::"
FOUR = chain(WHERE, DECIDE, PLATFORM, BINARIO)
THREE = chain(WHERE, DECIDE, BINARIO)
TWO = chain("single-choice\nprompt: First\n- [x] yes\n- [ ] no", "single-choice\nprompt: Second\n- [ ] no\n- [x] yes", ends="", prompt="Two questions.")
ALONE = chain("single-choice\nprompt: Where?\n- [x] here\n- [ ] there", ends="", prompt="Only one.")
PICK = ":::exercise single-choice\nprompt: Pick the greeting\n- [x] ciao\n- [ ] tavolo\n:::"
STATION = ":::exercise single-choice\nprompt: Qual è la stazione?\n- [x] la stazione\n- [ ] la scuola\n:::"
TRAIN = ":::exercise true-false\nprompt: Vero o falso?\n- Il treno parte alle nove. => false\n:::"
SECOND = ":::exercise yes-no\nprompt: Sì o no?\n- Il binario è il secondo? => yes\n:::"


def page_of(name, body, where="", more=None):
    @scene("exercises/followup: " + name)
    def at(s):
        os.environ["PATH"] = ""
        s.door()
        one = K().document(s, K().front("A dialogue to follow up", "it", body))
        if more:
            more(s, one)
        s.opens("/studio/doc/%s%s" % (one, where))


page_of("a chain of four", FOUR + "\n\n" + AFTER)
page_of("a chain of four, in the editor", FOUR + "\n\n" + AFTER, "/edit")
page_of("a chain of one", ALONE + "\n\n" + AFTER)
page_of("a chain of one, in the editor", ALONE + "\n\n" + AFTER, "/edit")


def a_deck_for_them(s, one):
    K().file(s, "/studio/api/docs/%s/images" % one, "cat.png", K().PNG)
    D.deck(s, "Da una pagina", "it", [])


page_of("three exercises, and a deck", STATION.replace("stazione?\n", "stazione?\nimage: images/cat.png\n") + "\n\n" + TRAIN + "\n\n" + SECOND, more=a_deck_for_them)


def in_a_deck(name, exercises, page="study"):
    @scene("exercises/followup: " + name)
    def at(s):
        os.environ["PATH"] = ""
        s.door()
        s.opens("/exercises/deck/%s/%s" % (D.deck(s, "Dialoghi", "it", [(e, []) for e in exercises]), page))


in_a_deck("a deck with a chain", [THREE, PICK], "")
in_a_deck("a deck with a chain, studied", [THREE, PICK])
in_a_deck("a chain of two, studied", [TWO])
in_a_deck("a chain, crammed", [THREE], "cram#all")
in_a_deck("a deck to make chains in", [THREE, STATION, TRAIN, SECOND], "")
