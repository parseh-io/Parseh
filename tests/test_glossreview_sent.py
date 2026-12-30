# SPDX-License-Identifier: GPL-3.0-or-later
"""AN ITALIAN WIKTIONARY OF ANOTHER BUILD, and a gloss in it: what tests/test_glossreview_e2e.py sends between two real
installs.  The checks of a review sent to a computer are tests/smart/fn/glosses-reviewed.py's."""
import os

import test_glossdoubt as D
import texts

INFO = "Disciplina che studia i calcolatori."


def rebuilt(d, casa=None, example="Torno a casa."):
    """The Italian Wiktionary of ANOTHER BUILD in the folder `d`: row 1 is informatica, where the fixture's row 1 is casa;
    casa is row 2 with the definition `casa`, or not there."""
    import dictdoor_harness
    import owndict
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "it.own.wiktionary.db")
    if os.path.exists(p):
        os.remove(p)
    w = owndict.Writer(p, "it")
    w.add({"word": "informatica", "pos": "noun", "page": "informatica", "senses": [{"gloss": INFO}]})
    if casa:
        w.add({"word": "casa", "pos": "noun", "page": "casa", "senses": [{"gloss": casa, "examples": [{"text": example}]}]})
    w.close(dictdoor_harness._meta("it.wiktionary", "Italian Wiktionary"))


def gloss_informatica(eid):
    """Its one sentence glossed in texts.STORE, its second chunk doubtful."""
    return texts.keep_sentence("it", "en", INFO, {"chunks": [
        {"fa": "Disciplina che studia", "en": "a discipline that studies"},
        {"fa": "i calcolatori.", "en": "the reckoners", "doubt": D.doubt(silent=True)}],
        "by": "parseh", "made": {"levels": ["dictionary"]}}, "dictionary:%s" % eid)
