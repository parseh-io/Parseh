#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""THE ONE SEAM the pages and the glossing option call (docs/glossing.md "The seam").

    glossing.gloss_units(code, gloss, units, ...)      # the glossing option: glossland.region's units in,
                                                       # each chunk's kana, tr, voc, en and evidence out
    glossing.choose_at(code, gloss, sentence, span)    # a vocabulary tool: one WordChoice

a0.8.7 turn A: the signatures and the shapes.  Built in workstreams E (the chooser) and G (the chunk's phrase).
"""

# The witnesses of the chooser, by the names the record of evidence keeps (docs/glossing.md "The record").
WITNESSES = ("unit", "grammar", "pos", "government", "neighbours", "translation", "links", "nearness", "field",
             "earlier", "frequency", "first", "model")
# What a chose names: a lexicon sense or unit, a grammar word, a template (an ending), the translation's word alone,
# or the first sense where nothing settled it.
CHOSE = ("sense", "unit", "grammar", "template", "translation", "first")
# Where a chunk's `en` came from: the chunk translated alone, the part of the sentence's translation answering it,
# a phrase composed in order from the chosen meanings.
EN_FROM = ("alone", "span", "composed")
EVIDENCE_V = 1


def gloss_units(code, gloss, units, variety=None, context=None, say=None, cancel=None):
    """Gloss every chunk to do of these units (glossland.region's form).  -> [{"key", "address", "chunks": [{"j",
    "fa", "kana", "tr", "voc", "en", "evidence"}], "words": [WordChoice]}], one per unit, every chunk of each sentence
    in order; a chunk not to do carries its fa only.  `say(done, total)`, `cancel()` as glosslexicon.compile_words."""
    raise NotImplementedError("workstreams E and G")


def choose_at(code, gloss, sentence, span, variety=None, context=None):
    """The word or unit at `span` of `sentence`, chosen in that sentence.  -> WordChoice."""
    raise NotImplementedError("workstream E")
