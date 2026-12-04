#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""StoryWeaver's Hindi stories, from the public snapshot only.

WHERE (6.3).  `global-asp/pb-source`: Markdown made in 2016 from Pratham Books'
stories as StoryWeaver published them, 146 in Hindi and 395 in English, the
two sharing a story number; all marked `[CC-BY]` (StoryWeaver: "The license
that has been used for all stories and images is the CC BY 4.0 license").
One archive of one commit (1.7 MB), checked by its content as
storybooks.py's are.

ONLY THIS SNAPSHOT, NEVER THE LIVE SITE: the site has no official bulk route,
its terms speak of "personal use", and a 2025 talk mentions AI-assisted
community translations, which the site does not mark.  The snapshot is from
2016, before any of that.

CHECKED BEFORE BUILDING (2026-12-04): 137 stories are in both languages; 110
of them have the same number of pages on both sides, and the 27 others are
left out.  Ten of the 110, drawn at random and read side by side, line up
page by page; the English is a free rendering (a page's sentences are often
cut differently), and in one of the ten a closing page carries other
sentences than its Hindi -- which is why a page pairs sentence by sentence
only when both sides have as many sentences, and otherwise only whole and
short.  Pairing is storybooks.py's.

CREDIT, as StoryWeaver asks: title, author, illustrator, translator,
Pratham Books as the publisher, StoryWeaver as the platform, CC BY 4.0, and
the year of the snapshot.  The snapshot names no donor.
"""
import os
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
if os.path.dirname(HERE) not in sys.path:
    sys.path.insert(0, os.path.dirname(HERE))
import outside                                     # noqa: E402
from outside import storybooks                     # noqa: E402

NAME = "StoryWeaver"
LICENCE = "CC BY 4.0"
PUBLISHER = "Pratham Books"
REPO = "global-asp/pb-source"
COMMIT = "9ea530dfb0011dd1cbaf42e6ffe74aa3ef5733ed"
YEAR = "2016"
DIGEST = "6503e4a521b33fd9e2146fbddeb80e226dd7e0a76d5ff6776c66d9968c6cdc27"
LANGS = ("hi",)


def archive_url():
    return "https://codeload.github.com/%s/tar.gz/%s" % (REPO, COMMIT)


def story_url(lang, name):
    return "https://github.com/%s/blob/%s/%s/%s" % (REPO, COMMIT, lang, name)


def offered(code, gloss):
    return (code, gloss) in (("hi", "en"), ("en", "hi"))


def credit(story, other, lang, name, other_lang, other_name):
    tr = story["meta"].get("Translation") or other["meta"].get("Translation") or ""
    return {"collection": NAME, "licence": LICENCE, "publisher": PUBLISHER,
            "platform": "StoryWeaver (storyweaver.org.in)", "year": YEAR,
            "title": story["title"], "title_other": other["title"],
            "author": story["meta"].get("Text", ""),
            "illustrator": story["meta"].get("Illustration", ""),
            "translator": tr,
            "link": story_url(lang, name), "link_other": story_url(other_lang, other_name)}


def pairs_from(code, gloss, stories, counts=None, fits=storybooks.default_fits):
    """Yield outside.Pair: `stories` {lang: {number: (name, text)}}."""
    counts = counts if counts is not None else outside.Counts()
    if not offered(code, gloss):
        return
    src_all, dst_all = stories.get(code, {}), stories.get(gloss, {})
    for num in sorted(src_all):
        name, text = src_all[num]
        story = storybooks.parse(text)
        if num not in dst_all:
            counts.leave("a story with no %s text" % gloss)
            continue
        oname, otext = dst_all[num]
        other = storybooks.parse(otext)
        if not storybooks.is_cc_by(story) or not storybooks.is_cc_by(other):
            counts.leave("a story not marked CC BY")
            continue
        if len(story["pages"]) != len(other["pages"]):
            counts.leave("a story whose two texts have a different number of pages")
            continue
        counts.note("stories paired")
        cred = credit(story, other, code, name, gloss, oname)
        for i, j, a, b in storybooks.pair_pages(code, gloss, story["pages"], other["pages"],
                                                counts, fits):
            if not outside.in_script(code, a) or not outside.in_script(gloss, b):
                counts.leave("not in the language's script")
                continue
            counts.take()
            yield outside.Pair(a, b, "storyweaver:%s:%d.%d" % (num, i, j), cred,
                               outside.TATOEBA_LEVEL)


def fetch_pairs(code, gloss, workdir, counts=None, say=None, cancel=None,
                fits=storybooks.default_fits):
    if not offered(code, gloss):
        return
    with outside.fetched(archive_url(), workdir, "pb-source.tar.gz", say=say, cancel=cancel) as p:
        got, digest = storybooks.read_archive(p, (code, gloss))
    if digest != DIGEST:
        raise outside.Refused("the stories of %s are not the ones this Parseh was written for, "
                              "so they were not used" % REPO)
    yield from pairs_from(code, gloss, got, counts, fits)
