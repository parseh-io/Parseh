#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Common Voice's sentences, alone: every language that has the file.

WHERE (6.6).  Common Voice's public folder, `github.com/common-voice/
common-voice`, `server/data/<lang>/`, frozen in 2022-2023 (the files read here
last changed between November 2022 and May 2023), with a CC0 licence file and
no terms; its README: the sentences "are released under a CC0 public domain
Creative Commons license".  One file of one commit, from
raw.githubusercontent.com, its SHA-256 written below.  NEVER the Mozilla Data
Collective.

ONLY `sentence-collector.txt` (decided): sentences contributors sent in,
under 15 words, each accepted by two reviewers ("Each sentence requires at
least two upvotes from human validation").  Left out, file by file:
`wiki.*.txt` (Wikipedia sentences taken three an article, no article named,
so they cannot be credited), Catalan's `frases_agenda.txt` and
`wikidata_sentences.txt` (a template wrote them), `covost2-ca.txt`
(translations, which come as pairs: covost.py), Persian's `sentences01.txt`
to `sentences20.txt` (the pull request that added them names no source), and
every other file (books, parliaments, news wires): not read.

The two Catalan template files ARE fetched, by covost.py, for one purpose: a
CoVoST pair whose Catalan sentence is in one of them is left out.

No recording, no speaker: these files hold neither.  Mozilla's request not to
re-share its datasets (Legal Terms, section 2) was read by the owner, who
decided to use this CC0 text with credit.

CHINESE is `zh-CN` (the simplified script Parseh's Chinese is written in).
"""
import os
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
if os.path.dirname(HERE) not in sys.path:
    sys.path.insert(0, os.path.dirname(HERE))
import outside                                     # noqa: E402

NAME = "Mozilla Common Voice"
LICENCE = "CC0"
REPO = "common-voice/common-voice"
COMMIT = "f8f0dc3ecfb888241ddb5a7e5244f4c1ef564a36"
RAW = "https://raw.githubusercontent.com/%s/%s/server/data/" % (REPO, COMMIT)

# key -> (folder, size, SHA-256 of sentence-collector.txt), read 2026-12-04
FILES = {
    "fa": ("fa", 2342386, "b5dec2955e266875071c3c48e2dcb4bc8232b593fe1ef8c5fd1d1da29b57d571"),
    "hi": ("hi", 4038286, "0de9bc2283188445d3a564974a688083fe6d9c29f11c3c31b4e01dc25af1885c"),
    "ar": ("ar", 3885343, "438817d8a0de050edfe4d1da10c7b3d9d77702db44d446f9e08e53f012f6e27e"),
    "ca": ("ca", 1169385, "22c0bdd9b6419bcce12bb9a47bedad5871f43206b22a347334aabc0a58c41e4c"),
    "en": ("en", 2803252, "31ac8e200449ebd7aee4a8c6bd16d4dafd076cf11f7c3efe1035f0283712d136"),
    "it": ("it", 155068, "5917d71dc7e6e245becc1b50df04a650aea6877737bca3a9b60541b3f230c86e"),
    "de": ("de", 1981197, "de6bd33fc5742350690fa4be6197aafd9be2c6c9fe4b70b8c5c8670971acc117"),
    "es": ("es", 515674, "0a125f0d1cd892c5d727abb8006f5fb964ef9fe1e41bdf4afd3c4b845c47286b"),
    "fr": ("fr", 4471382, "214f3d5b0110e86e3f2018ca6971b918db8ad5cc4c5612ebab58cd0849fb0715"),
    "ja": ("ja", 594641, "964acfaa4c6ed0f968fbeb152300ab800bb30fce5b2e4c234201ffb3a971598b"),
    "tr": ("tr", 1557129, "28e2d0955f640d001dd90c6205c1e55cde18528a2bed45cc99389bc0d4058ece"),
    "zh": ("zh-CN", 40528, "c3431534ec4dc0a087546c6e9f254295babec6a42f70bce738da629d41c76ca8"),
}
# Catalan's sentences a template wrote (for covost.py's check only)
TEMPLATES = {
    "frases_agenda.txt": (8020306, "b0793b5935194bc617fa93cfc981e6bd7e1c82ce42dabbe31feef82d79252145"),
    "wikidata_sentences.txt": (1256598, "34e09e66dfe77b7a879efdbec3a9cf4cae9e02a463e5f04f305ef3faa39e1bd6"),
}


def offered(code):
    """Only the language itself: a variety (Egyptian Arabic) is not written
    in Common Voice's standard Arabic file."""
    return code in FILES


def file_url(code):
    return RAW + "%s/sentence-collector.txt" % FILES[code][0]


def credit(code):
    return {"collection": NAME, "licence": LICENCE,
            "link": "https://github.com/%s/blob/%s/server/data/%s/sentence-collector.txt"
                    % (REPO, COMMIT, FILES[code][0])}


def solos_from(code, text, counts=None):
    """Yield outside.Solo out of one sentence-collector.txt."""
    counts = counts if counts is not None else outside.Counts()
    cred = credit(code)
    seen = set()
    for n, line in enumerate(text.splitlines(), 1):
        s = outside.rtl_order(code, outside.clean(line))
        if not s:
            continue
        counts.note("lines read")
        if not outside.in_script(code, s):
            counts.leave("not in the language's script")
            continue
        if s in seen:
            counts.leave("the same sentence again")
            continue
        seen.add(s)
        counts.take()
        yield outside.Solo(s, "commonvoice:%s:%d" % (FILES[code][0], n), cred, None)


def fetch_solos(code, workdir, counts=None, say=None, cancel=None):
    if not offered(code):
        return
    _folder, size, sha = FILES[code]
    with outside.fetched(file_url(code), workdir, "cv-%s-sentence-collector.txt" % code,
                         sha256=sha, say=say, cancel=cancel, size=size) as p:
        with open(p, encoding="utf-8") as f:
            text = f.read()
    yield from solos_from(code, text, counts)


def template_sentences(workdir, say=None, cancel=None):
    """The Catalan sentences a template wrote, cleaned, as a frozenset."""
    out = set()
    for name, (size, sha) in TEMPLATES.items():
        with outside.fetched(RAW + "ca/" + name, workdir, "cv-ca-" + name, sha256=sha, say=say,
                             cancel=cancel, size=size) as p:
            with open(p, encoding="utf-8") as f:
                out.update(outside.clean(l) for l in f if l.strip())
    return frozenset(out)
