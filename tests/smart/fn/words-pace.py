# SPDX-License-Identifier: GPL-3.0-or-later
"""HOW LONG A PRACTICE PACK'S BUILD TAKES, SAID BEFORE IT STARTS (a0.8.11, lib/wordpace.py): what was measured here for this
pack and these parts, or nothing at all."""
import os

from fn import test
import glossjob
import scene
import wordpace

back = scene.LOADED["dictionary-fn"].back


def store(t):
    back(glossjob)
    glossjob.PACE_STORE = os.path.join(str(t.tmp), "glosspace.json")
    glossjob._PACE.clear()


@test("pace: the last build of this pack with these parts says the next one's time")
def _(t):
    store(t)
    sig = wordpace.signature("hi", "en", False, True, True)
    t.eq(wordpace.expected(sig, 8000), None, "never built here: not known")
    wordpace.note(sig, 180.0, 8000)
    t.eq([wordpace.expected(sig, 8000)["say"], wordpace.expected(sig, 12000)["say"]], ["about 3 minutes", "about 4 minutes"], "built once: that time, and more for more sentences")
    glossjob._PACE.clear()
    t.eq(wordpace.expected(sig, 8000)["seconds"], 180.0, "and it is still known when Parseh starts again")


@test("pace: what was measured of something else is not this build's time")
def _(t):
    store(t)
    wordpace.note(wordpace.signature("hi", "en", False, True, True), 180.0, 8000)
    for name, sig in (("another language", ("fa", "en", False, True, True)), ("with the sentence model", ("hi", "en", True, True, True)),
                      ("without the analyzer", ("hi", "en", False, False, True)), ("without a dictionary", ("hi", "en", False, True, False))):
        t.eq(wordpace.expected(wordpace.signature(*sig), 8000), None, name + ": not known yet")
    sig = wordpace.signature("hi", "en", False, True, True)
    t.eq([wordpace.expected(sig, 20000), wordpace.expected(sig, 3000), wordpace.expected(sig, 0)], [None] * 3, "nor where the sentences are more than twice as many, or fewer than half")
    wordpace.note(sig, 0, 8000)
    t.eq(wordpace.expected(sig, 8000)["seconds"], 180.0, "a build that says no time changes nothing")
