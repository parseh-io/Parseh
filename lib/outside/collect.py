#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The outside collections a pair has, what each costs, and fetching one.

lib/getcorpus.py asks this module, where it gets a pair's sentences from
Tatoeba (the improvements brief 6.8): `offered(code, gloss)` lists each
collection the pair has -- its name, licence, where it comes from, what it
downloads and keeps -- for plan() and the pair's page, which ticks every one
at first; `fetch(key, ...)` yields its pairs (outside.Pair) or its sentences
(outside.Solo), every check of its reader done.

THE ORDER IS THE DRAWING ORDER: the translated ones (source 1: CoVoST and the
stories level with Tatoeba, then Global Voices and Mizan), then
the ones nobody translated (source 5: Common Voice, then the treebanks).

A VARIETY GETS ONLY WHAT IS WRITTEN IN IT (decided for Egyptian Arabic): no
collection here is, so a variety is offered none.

CoVoST needs pyarrow: without it the collection is still listed, with the
sentence saying why it cannot be had (`why`), and is not ticked.
"""
import os
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
if os.path.dirname(HERE) not in sys.path:
    sys.path.insert(0, os.path.dirname(HERE))
import outside                                     # noqa: E402
from outside import (commonvoice, covost, globalvoices,  # noqa: E402
                     mizan, storybooks, storyweaver, treebank)

# WHAT EACH COSTS, MEASURED (2026-12-04, docs/words.md "Sentences from outside
# Tatoeba"): the bytes a computer transfers for the pair.  CoVoST: the copy's
# sentence columns of both configs, read in parts, and the authors' two TSV
# archives (Catalan: and Common Voice's two template files).  Global Voices:
# the link file, the language's zip, the English zip's central directory and
# the English stories the links name.
CENTRAL_DIRECTORY = 13_882_245
DOWNLOAD = {
    ("covost", "fa"): 5_343_970 + 45_170_445 + 3_864_623 + 26_148_420,
    ("covost", "ca"): 15_519_128 + 42_965_354 + 5_021_926 + 24_167_201 + 8_020_306 + 1_256_598,
    ("covost", "ar"): 542_051 + 44_137_761 + 109_802 + 25_301_304,
    ("globalvoices", "fa"): 58_025 + 2_084_978 + CENTRAL_DIRECTORY + 7_826_228,
    ("globalvoices", "ca"): 110_241 + 4_503_827 + CENTRAL_DIRECTORY + 8_706_486,
    ("globalvoices", "hi"): 14_706 + 620_523 + CENTRAL_DIRECTORY + 1_095_449,
    ("globalvoices", "ar"): 341_774 + 13_581_877 + CENTRAL_DIRECTORY + 77_157_556,
    # Mizan: its one package, whole (the same both ways)
    ("mizan", "fa"): mizan.FILE[0],
}
# the stories' three archives, fetched for any language (sizes of 2026-12-04)
STORY_ARCHIVES = 1_166_455 + 746_355 + 1_467_624
STORYWEAVER_ARCHIVE = 1_681_460
# a Global Voices pair not measured: the English stories it reads are about this
# many bytes for each byte of its link file (measured 74 to 225, 134 for Persian)
GV_PER_LINK_BYTE = 150

# HOW MANY EACH GIVES INSIDE THE CORPUS'S LENGTH RANGE, measured (the readers'
# counts, docs/words.md), and about what a kept one costs in the corpus: a pair
# and its index, a sentence and its.  None where it was not measured.
SENTENCES = {
    ("covost", "fa"): 247_604, ("covost", "ca"): 339_620, ("covost", "ar"): 240_750,
    ("storybooks", "fa"): 693, ("storybooks", "hi"): 615, ("storybooks", "ar"): 317,
    ("storybooks", "ca"): 23, ("storybooks", "de"): 718, ("storybooks", "es"): 739,
    ("storybooks", "it"): 677, ("storybooks", "ja"): 124, ("storybooks", "tr"): 711,
    ("storybooks", "zh"): 228, ("storybooks", "fr"): 722,
    ("storyweaver", "hi"): 1_632,
    ("globalvoices", "fa"): 1_635, ("globalvoices", "ca"): 5_845, ("globalvoices", "hi"): 346,
    ("globalvoices", "ar"): 10_551,
    # Mizan, measured 2026-12-15 on the Persian corpora with its checked list (each way: the side learned decides
    # the length range and the repeats)
    ("mizan", "fa"): 266_102, ("mizan", "en"): 265_673,
    ("commonvoice", "fa"): 36_779, ("commonvoice", "hi"): 28_938, ("commonvoice", "ar"): 53_222,
    ("commonvoice", "ca"): 24_750, ("commonvoice", "en"): 61_314, ("commonvoice", "it"): 3_215,
    ("commonvoice", "de"): 38_759, ("commonvoice", "es"): 11_831, ("commonvoice", "fr"): 94_693,
    ("commonvoice", "ja"): 8_872, ("commonvoice", "tr"): 30_088, ("commonvoice", "zh"): 447,
    ("UD_Persian-PerDT", "fa"): 22_048, ("UD_Persian-Seraji", "fa"): 2_979,
    ("UD_Catalan-AnCora", "ca"): 6_984,
}
PAIR_BYTES, SOLO_BYTES = 350, 220
# WHAT A COLLECTION KEEPS, MEASURED where PAIR_BYTES would say too little: the corpus file's growth once it was
# taken (Mizan's novel sentences are longer than the others': 549 and 463 bytes a pair, 2026-12-15)
KEPT = {("mizan", "fa"): 146_001_920, ("mizan", "en"): 123_002_880}

TRANSLATED = ("covost", "storybooks", "storyweaver", "globalvoices", "mizan")

# THE FETCH RULES OF EACH COLLECTION (a0.8.5, the new-collections brief B): a number recorded with the collection
# when it is fetched (meta `outside`, each collection's `rules`), so that sentences fetched by an older Parseh say
# so on the pair's page and in Settings -> Reading help, and are got again with one press.  A record without one
# counts as 1.  RAISE A NUMBER BY HAND when a change made ONLY AT THE FETCH alters what the corpus holds: a new
# release or file pinned (a RELEASE, a COMMIT, a FILE's size and digest, Mizan's checked list), or a fetcher that
# keeps different rows.  A fix that can be applied when the pack is built is made there instead (lib/wordpack.py's
# `mend_outside`, RULE_GV_CUT, RULE_COVOST_RANK: the a0.8.3 fixes) and raises nothing.  tests/test_older_downloads.py
# ties each collection's pins to its number: a pin changed without a raise fails it.  Tatoeba's own part has its
# number in lib/getcorpus.py (TATOEBA_RULES).  docs/words.md "Sentences fetched by an older Parseh".
FETCH_RULES = dict({"covost": 1, "storybooks": 1, "storyweaver": 1, "globalvoices": 1, "mizan": 1,
                    "commonvoice": 1}, **{name: 1 for name in treebank.TREEBANKS})


def rules_of(record):
    """The fetch rules a recorded collection (meta `outside`'s entry) was fetched by: 1 where none is written."""
    try:
        return int((record or {}).get("rules", 1))
    except (TypeError, ValueError, AttributeError):
        return 1


def _other(code, gloss):
    """The language that is not English in a pair with English, else None."""
    if gloss == "en":
        return code
    if code == "en":
        return gloss
    return None


# CoVoST's sentences lie between the recordings in large files, so they come in
# hundreds of small parts: the page says so beside its tick, where the choice is
# made (owner, 4 December 2026)
COVOST_SLOW = ("Slow to fetch: its sentences lie between the recordings in large files, so they come in "
               "hundreds of small parts. Allow several minutes, more the first time a pair with English is "
               "fetched (its English sentences are then kept here for the next one).")


def _entry(key, name, licence, where, kind, group, download, sentences, why="", slow="", kept=None):
    if kept is None and sentences is not None:
        kept = sentences * (PAIR_BYTES if kind == "pairs" else SOLO_BYTES)
    return {"key": key, "name": name, "licence": licence, "where": where, "kind": kind,
            "group": group, "download": download, "sentences": sentences, "kept": kept,
            "measured": sentences is not None, "why": why, "slow": slow}


def offered(code, gloss):
    """[collection] the pair (code, gloss) has, in drawing order: each a dict
    {key, name, licence, where, kind: pairs|solo, group, download (bytes, None
    where not known), sentences (measured, in the length range), kept (bytes,
    about), measured, why ('' or the sentence saying why it cannot be had)}."""
    out = []
    variety = "." in code or "." in gloss
    other = _other(code, gloss)
    if not variety and other in covost.LANGS:
        ok, why = covost.available()
        out.append(_entry("covost", "CoVoST 2", "CC0",
                          "the sentence columns of fixie-ai/covost2 on Hugging Face (its recordings are never "
                          "fetched) and the authors' own files", "pairs", outside.TATOEBA_LEVEL,
                          (DOWNLOAD[("covost", other)] - sum(covost.COPY_BYTES[c] for c, _l in covost.configs(code, gloss))
                           + covost.copy_bytes(code, gloss) if ("covost", other) in DOWNLOAD else None),
                          SENTENCES.get(("covost", other)),
                          "" if ok else why, slow=COVOST_SLOW))
    if not variety and other:
        out.append(_entry("storybooks", "African Storybook", storybooks.LICENCE,
                          "Global Storybooks' stories on GitHub (global-asp)", "pairs", outside.TATOEBA_LEVEL,
                          STORY_ARCHIVES, SENTENCES.get(("storybooks", other))))
    if storyweaver.offered(code, gloss):
        out.append(_entry("storyweaver", "StoryWeaver", storyweaver.LICENCE,
                          "Pratham Books' stories, the public snapshot on GitHub (global-asp/pb-source)", "pairs",
                          outside.TATOEBA_LEVEL, STORYWEAVER_ARCHIVE, SENTENCES.get(("storyweaver", other))))
    if not variety and globalvoices.offered(code, gloss):
        dl = DOWNLOAD.get(("globalvoices", other))
        if dl is None:
            lf = globalvoices.FILES[globalvoices.link_file(code, gloss)][0]
            z = globalvoices.FILES.get("%s.zip" % globalvoices.opus(other))
            # the English stories read, and the language's own (a zip read in parts where it has no digest):
            # never more than the zip itself -- Spanish's link file promised 1.26 GB of a 366 MB zip
            en = globalvoices.FILES["en.zip"][0]
            own = z[0] if z and z[2] else min(CENTRAL_DIRECTORY + GV_PER_LINK_BYTE * lf, z[0] if z else 1 << 62)
            dl = lf + own + min(CENTRAL_DIRECTORY + GV_PER_LINK_BYTE * lf, en)
        out.append(_entry("globalvoices", "Global Voices", globalvoices.LICENCE,
                          "OPUS's Global Voices %s (only the stories a link names)" % globalvoices.RELEASE,
                          "pairs", outside.GLOBAL_VOICES, dl, SENTENCES.get(("globalvoices", other))))
    if not variety and mizan.offered(code, gloss):
        out.append(_entry("mizan", "Mizan", mizan.LICENCE,
                          "OPUS's Mizan %s (English novels and their published Persian translations)" % mizan.RELEASE,
                          "pairs", mizan.group(code, gloss), DOWNLOAD[("mizan", "fa")],
                          SENTENCES.get(("mizan", code)), kept=KEPT.get(("mizan", code))))
    if not variety and commonvoice.offered(code):
        out.append(_entry("commonvoice", "Mozilla Common Voice", commonvoice.LICENCE,
                          "Common Voice's sentence collector on GitHub", "solo", 2,
                          commonvoice.FILES[code][1], SENTENCES.get(("commonvoice", code))))
    if not variety:
        for name in treebank.for_language(code):
            t = treebank.TREEBANKS[name]
            out.append(_entry(name, name.replace("_", " ").replace("UD ", "Universal Dependencies "), t[1],
                              "Universal Dependencies 2.19 on GitHub", "solo", 3,
                              sum(size for size, _sha in t[4].values()), SENTENCES.get((name, code))))
    return out


def fetch(key, code, gloss, workdir, counts, say=None, cancel=None, fits=None, extra=(), meter=None):
    """Yield the collection's pairs or sentences for (code, gloss).  `fits(text)`:
    the corpus's length range for a sentence of the language learned (the stories
    pair a whole page only where it fits); `extra`: Tatoeba's pairs, which train
    Global Voices' same-meaning test with its own."""
    def fits2(c, text):
        return fits(text) if (fits and c == code) else True

    if key == "covost":
        yield from covost.fetch_pairs(code, gloss, workdir, counts, say=say, cancel=cancel, meter=meter)
    elif key == "storybooks":
        yield from storybooks.fetch_pairs(code, gloss, workdir, counts, say=say, cancel=cancel,
                                          fits=lambda c, t: fits2(c, t) and storybooks.default_fits(c, t))
    elif key == "storyweaver":
        yield from storyweaver.fetch_pairs(code, gloss, workdir, counts, say=say, cancel=cancel,
                                           fits=lambda c, t: fits2(c, t) and storybooks.default_fits(c, t))
    elif key == "globalvoices":
        yield from globalvoices.fetch_pairs(code, gloss, workdir, counts, say=say, cancel=cancel, extra=extra,
                                            fits=(lambda c, s, g, d: fits(s)) if fits else None, meter=meter)
    elif key == "mizan":
        yield from mizan.fetch_pairs(code, gloss, workdir, counts, say=say, cancel=cancel, fits=fits, meter=meter)
    elif key == "commonvoice":
        yield from commonvoice.fetch_solos(code, workdir, counts, say=say, cancel=cancel)
    elif key in treebank.TREEBANKS:
        yield from treebank.fetch_solos(code, workdir, counts, say=say, cancel=cancel, names={key})
    else:
        raise KeyError(key)


def where(key, code, gloss):
    """(the address, the digests) of what a collection reads, for the corpus's
    `coll` table: what stays of the fetched files."""
    if key == "covost":
        shas = [covost.OWN_SHA256[c] for c, _l in covost.configs(code, gloss)]
        shas += [v[1] for c, _l in covost.configs(code, gloss) for _k, v in sorted(covost.FILES[c].items())]
        return covost.BASE, ",".join(shas)
    if key == "storybooks":
        return (",".join(storybooks.archive_url(r) for r in sorted(storybooks.REPOS)),
                ",".join(storybooks.REPOS[r][2] for r in sorted(storybooks.REPOS)))
    if key == "storyweaver":
        return storyweaver.archive_url(), storyweaver.DIGEST
    if key == "globalvoices":
        lf = globalvoices.link_file(code, gloss)
        return globalvoices.BASE + lf, globalvoices.FILES[lf][2] or ""
    if key == "mizan":
        return mizan.URL, mizan.FILE[2]
    if key == "commonvoice":
        return commonvoice.file_url(code), commonvoice.FILES[code][2]
    if key in treebank.TREEBANKS:
        t = treebank.TREEBANKS[key]
        return (treebank.credit(key)["link"], ",".join(sha for _s, sha in t[4].values()))
    return "", ""
