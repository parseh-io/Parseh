#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""NLLB-200 distilled 1.3B: ONE translation model for every direction, run by CTranslate2 on this computer (a0.8.3).

A PROVIDER of lib/translators.py (its docstring is the contract).  Everything Parseh knows of NLLB is here, in
its licence entry and in the guide's page about it; the rest of Parseh asks the registry.

WHAT IT IS.  NLLB-200 ("No Language Left Behind"), Meta's translation model of July 2022 for 200 languages, in
its distilled 1.3-billion-parameter size, as OpenNMT converted it to CTranslate2 with 8-bit weights:
OpenNMT/nllb-200-distilled-1.3B-ct2-int8 on Hugging Face, 1.4 GB.  ONE MODEL SERVES EVERY DIRECTION
(`shared`): it is got once, listed under every pair it serves as the same download, and removing it removes
it everywhere.  Of Parseh's languages it has all eleven and English, and any two of them, English or not.  It
is a sentence model: the seam cuts a text into sentences before it (`sentences`).

ITS LICENCE IS NON-COMMERCIAL: CC-BY-NC-4.0, not gated, and its card calls it a research model.  It is for
non-commercial use only, and its row, its licence entry and the guide's page say so.

HOW IT RUNS.  In the program the speech program is (lib/ct2translate.py, lib/getstt.py), as CTranslate2's guide
runs NLLB: the sentence's pieces (its tokenizer.json, read by the tokenizers the program has) behind the source
language's code and followed by "</s>", and the target language's code as the start of the answer
(lib/ct2worker.py's "tokenizer" style).  THE LANGUAGE CODES are FLORES-200's, the model's own spelling, and
live here only (FLORES below), as `zh-Hans` lives in the first provider's module.

THE FILES, PINNED: the repository at a COMMIT, and the size and SHA-256 of the four files CTranslate2 and the
tokenizer read (model.bin, config.json, shared_vocabulary.json, tokenizer.json), read from Hugging Face's own
listing on 2026-12-11 (the LFS files' SHA-256 from its API; the small files fetched at the commit and hashed).
The repository has no SentencePiece model of its own; its tokenizer.json is the one it was converted with.
Folder: mt/nllb/.
"""
import os
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import ct2translate                                           # noqa: E402
import languages                                              # noqa: E402

REPO = "OpenNMT/nllb-200-distilled-1.3B-ct2-int8"
REVISION = "70f572adafa4794890ce7826156a4209717855af"
FILES = {
    "config.json": ("bb11352c2579e31d4251500cd3d813beb6ab083c8a60268db52e9698c1c9cda2", 1071),
    "model.bin": ("89dc4b9eb7f4dcd3ff36023c9b1c55fcecb47ddc0df97ab31b068ef9cf194940", 1377755738),
    "shared_vocabulary.json": ("af53bfd0e6f726209e7325e45b87ab3b14e5856f7d42d7b9be91de3287c45267", 5921176),
    "tokenizer.json": ("e316b82de11d0f951f370943b3c438311629547285129b0b81dadabd01bca665", 17331176),
}
SOURCE = "Meta's NLLB-200 distilled 1.3B, converted to CTranslate2 by OpenNMT (Hugging Face: %s)" % REPO
LICENCE = "CC-BY-NC-4.0"
LICENCE_NOTE = "For non-commercial use only."
ENGINE_NAME = "CTranslate2 4.8.2"
ENGINE_LICENCE = "MIT"

# Parseh's codes as the model spells them (FLORES-200): the target's is the start of every answer
FLORES = {"fa": "pes_Arab", "ar": "arb_Arab", "ja": "jpn_Jpan", "zh": "zho_Hans", "hi": "hin_Deva",
          "tr": "tur_Latn", "de": "deu_Latn", "es": "spa_Latn", "fr": "fra_Latn", "it": "ita_Latn",
          "ca": "cat_Latn", "en": "eng_Latn"}

# WHAT IT NEEDS IN MEMORY WHILE IT WORKS, MEASURED on 2026-12-11: the worker's peak (VmHWM), reached while the
# model loads, 2.54 GB; 1.6 GB once loaded; on Linux x86_64, rounded up.  A sentence took 0.45 to 0.65 s there
# (4 threads); the model 1.1 s to load from a warm disk and 15 s from a cold one.
MEMORY = 2_600_000_000
MEASURED_ON = "2026-12-11, Linux x86_64, CTranslate2 4.8.2, int8, 4 threads: peak 2,537,467,904 bytes"

PROVIDER = {
    "id": "nllb",
    "name": "NLLB-200 distilled 1.3B",
    "source": SOURCE, "licence": LICENCE, "licence_note": LICENCE_NOTE,
    "engine": "ct2server",
    "engine_name": ENGINE_NAME, "engine_licence": ENGINE_LICENCE,
    "runs": "server",
    "sentences": True,
    "shared": True,
    "memory": MEMORY,
    # ITS SCORE IS A WITNESS OF THE CHOOSER for the pairs where the glosses it chose were read and kept (lib/glossscore.py
    # EARNED, 2026-12-23)
    "scorer": True,
    # THE SIGN IT KEEPS BETWEEN CHUNKS most often (lib/glossscore.py segmented, measured 2026-12-23)
    "segment_sign": "number",
    # WHAT A READER SHOULD KNOW OF ITS RELIABILITY: only what is known (the brief's default 10)
    # the owner, 2026-12-11: "remove the "and Parseh has not measured how often is wrong" as well as "Parseh has not
    # measured this translator"" -- the line says only that a machine made it and no person checked it
    "reliability": "A machine made it, and no person checked it.",
}


def present():
    """Not in the app mode: it runs a program of its own."""
    return ct2translate.present()


def folder():
    import translators
    return os.path.join(translators.MT_DIR, "nllb")


def can(a, b):
    return a != b and a in FLORES and b in FLORES


def why_none(a, b):
    if a == b:
        return "A translation is between two languages."
    return ("NLLB-200 has no model for %s → %s." % (languages.get_or_default(a).name,
                                                       languages.get_or_default(b).name))


def _here():
    return ct2translate.model_ready(folder(), FILES) and ct2translate.ready()


def available(a, b):
    return can(a, b) and _here()


def installed():
    """Every direction among its languages, where the one model is here: [(a, b)]."""
    if not _here():
        return []
    return sorted((a, b) for a in FLORES for b in FLORES if a != b)


def about(a, b):
    m = ct2translate.about(folder()) if can(a, b) else {}
    return dict(m, version=str(m.get("revision", ""))[:7]) if m else {}


def size(a, b):
    """The one model's bytes, whichever pair it is asked for (`shared`: the page counts it once)."""
    return ct2translate.folder_size(folder()) if can(a, b) else 0


def plan(a, b, probe=True):
    if not can(a, b):
        raise SystemExit("getnllb: %s" % why_none(a, b))
    return ct2translate.plan(folder(), FILES)


def build(a, b, say=print, progress=None, cancel=None):
    """Get the one model (whichever pair asked for it: it serves them all)."""
    if not can(a, b):
        raise SystemExit("getnllb: %s" % why_none(a, b))
    say("  NLLB-200 distilled 1.3B, one model for every pair of its languages (non-commercial use only)")
    return ct2translate.build(folder(), REPO, REVISION, FILES,
                              {"source": SOURCE, "licence": LICENCE, "engine": ENGINE_NAME,
                               "languages": sorted(FLORES)},
                              say=say, progress=progress, cancel=cancel)


def discard(a, b):
    return ct2translate.discard(folder())


def remove(a, b):
    """The one model, for every pair at once."""
    return ct2translate.remove(folder())


def engine():
    """No engine of its own to list: it runs in the speech program, which has its own row (Speech to text)."""
    return None


def translate(a, b, texts):
    return ct2translate.translate(folder(), "tokenizer", MEMORY, "NLLB-200", texts,
                                  source_prefix=[FLORES[a]], target_prefix=[FLORES[b]])


def translate_n(a, b, texts, n=4, prefixes=None):
    """[[(answer, score)]] per text: the beam's first n answers, each after its forced beginning (lib/glossown.py)."""
    return ct2translate.translate_n(folder(), "tokenizer", MEMORY, "NLLB-200", texts, n, prefixes,
                                    source_prefix=[FLORES[a]], target_prefix=[FLORES[b]])


def score(a, b, items, eos=True, per_piece=False):
    """[(source, target)] -> [(log-probability, pieces)]: how likely the model finds each target for its source
    (lib/glossscore.py); the FLORES codes as a translation has them, the target's left out of the score."""
    return ct2translate.score(folder(), "tokenizer", MEMORY, "NLLB-200", items,
                              source_prefix=[FLORES[a]], target_prefix=[FLORES[b]], eos=eos,
                              per_piece=per_piece)
