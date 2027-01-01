# SPDX-License-Identifier: GPL-3.0-or-later
"""HOW LONG A PRACTICE PACK'S BUILD TAKES HERE, said before it starts (a0.8.11; docs/words.md "How long a build takes").

Measured, never guessed: the last build of this very pack on this computer, with the same parts (the sentence model, the
word analyzer, a dictionary), and only by as much as its sentences have grown or shrunk since.  Another pack's pace is
not this one's (the public Hindi and Persian collections have as many sentences, and one takes four times the other), so
where nothing was measured the page says that it is not known yet.

Kept where glossing's own paces are (lib/glossjob.py, config/glosspace.json: this computer's speed, never synced), under
"words|<code>|<gloss>|<parts>": {"s_per_word": seconds a pair of sentences, "pairs", "at"}."""
import time

import glossjob

GROWN = 2.0                     # sentences this many times more, or fewer, than at the last build: not the same work


def signature(code, gloss, model, analyzer, dictionary):
    parts = [n for n, on in (("model", model), ("analyzer", analyzer), ("dictionary", dictionary)) if on]
    return "|".join(["words", code, gloss, ",".join(parts)])


def parts_here(code, gloss):
    """(model, analyzer, dictionary): what a build of the pair would use, as the builder takes them."""
    import os

    import lookup
    import wordspage
    import wordstore
    sm = wordspage.sentmodel_view(code, gloss)
    return (bool(sm["installed"] and sm["knows"] and wordstore.settings(code, gloss).get("sentence_model", True)),
            wordspage.analysis_view(code)["have"], os.path.isfile(lookup.path_for(code)))


def pairs_here(code, gloss):
    """How many pairs of sentences the collection here has, 0 where it does not say."""
    import corpus
    try:
        return int(str((corpus.about(code, gloss) or {}).get("pairs") or 0).replace(",", "").replace(" ", ""))
    except (ValueError, OSError):
        return 0


def note(sig, seconds, pairs):
    """A build that ended, and how long it took (not one that was stopped or failed)."""
    if seconds > 0 and pairs > 0:
        glossjob._pace_keep(sig, {"s_per_word": seconds / float(pairs), "pairs": pairs, "at": time.time()})


def expected(sig, pairs):
    """{"seconds", "day", "say"} of the next build, or None: not known yet."""
    got = glossjob.pace_kept(sig)
    was = (got or {}).get("pairs")
    if not got or not isinstance(was, int) or was < 1 or not pairs or not 1 / GROWN <= pairs / float(was) <= GROWN:
        return None
    s = got["s_per_word"] * pairs
    return {"seconds": round(s, 1), "day": time.strftime("%Y-%m-%d", time.localtime(got["at"])), "say": glossjob.duration(s)}


def view(code, gloss):
    """What the pair's page says before a build: expected(), or {} where it is not known yet."""
    return expected(signature(code, gloss, *parts_here(code, gloss)), pairs_here(code, gloss)) or {}
