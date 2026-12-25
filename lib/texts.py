# SPDX-License-Identifier: GPL-3.0-or-later
"""TEXTS AND THE SENTENCE STORE (a0.8.7, part B; the contract is docs/texts.md).

    import texts
    texts.split(text) -> [[sentence, ...], ...]          # paragraphs of sentences, as a new book's draft cuts them
    texts.chunks(sentences, code, variety=None) -> [[chunk, ...], ...]
                                                        # each sentence in sense groups, by THE cut a book added and
                                                        # glossed by Parseh gets: lib/draft.py _cut_all (the analyzer's
                                                        # help where Settings chose it, a variety's own lists)
    texts.sentence_hash(code, gloss, s) -> 20 hex        # the store's name for a sentence in a pair

THE ONE DOOR FOR "A TEXT -> ITS CHUNKS".  A text on the shelf and a dictionary entry's definitions and examples are cut
here and nowhere else, so they are cut exactly as a book is: the same paragraphs and sentences (draft.paragraphs,
draft.sentences) and the same chunks (draft._cut_all, way "phrase": the add pages' "sense groups").  Nothing here
cuts by its own rules.
"""
import hashlib
import re

import draft

WAY = "phrase"          # sense groups (chunker.WAYS); a book's own default is one chunk a sentence


def split(text):
    """The text as paragraphs of sentences, the draft's own cut: a blank line ends a paragraph (a text with none is
    taken a line to a paragraph), a run of terminators ends a sentence."""
    out = []
    for p in draft.paragraphs(text or ""):
        ss = draft.sentences(p)
        if ss:
            out.append(ss)
    return out


def chunks(sentences, code, variety=None):
    """Each sentence cut into its chunks, as a book added and glossed by Parseh is cut (draft._cut_all)."""
    return draft._cut_all(list(sentences), code, WAY, variety)


def sentence_hash(code, gloss, s):
    """sha256 of "code:gloss:" and the sentence with its spaces made single and its ends trimmed, 20 hex."""
    norm = re.sub(r"\s+", " ", s or "").strip()
    return hashlib.sha256(("%s:%s:%s" % (code, gloss, norm)).encode("utf-8")).hexdigest()[:20]
