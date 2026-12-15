#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Sentences from outside Tatoeba: seven collections, one reader each.

    lib/outside/covost.py        CoVoST 2's pairs (fa, ca, ar with English), the
                                 sentence from the third-party copy fixie-ai/covost2
    lib/outside/storybooks.py    Global Storybooks' CC BY stories, every language
    lib/outside/storyweaver.py   StoryWeaver's Hindi stories, the global-asp snapshot
    lib/outside/globalvoices.py  Global Voices, OPUS release v2018q4 (cite Tiedemann 2012)
    lib/outside/mizan.py         Mizan, Persian with English, OPUS release v1 (cite Kashefi 2018;
                                 acknowledge OPUS)
    lib/outside/commonvoice.py   Common Voice's sentence-collector.txt (no translation)
    lib/outside/treebank.py      the Persian and Catalan UD treebanks (no translation)

THE NAME IS NOT `collections`: lib/ is put first on sys.path by every program
of Parseh, and a package called `collections` there would stand in for
Python's own module of that name everywhere.

WHAT A READER IS (a0.8.0, workstream 6 of the words improvements brief).
Each reader fetches only the files it needs, from a FIXED address -- a commit
of a repository, a commit of the copy, a release of OPUS -- with the file's
SHA-256 written in its module wherever the file is fixed.  A file that does
not match is not used: the reader raises `Refused`, naming the file, and the
collection is left out of the pair (the pair is built without it).  It then
yields what it takes, each with every check of its section done:

  * a `Pair` (a sentence and its translation a person made) or a `Solo` (a
    sentence a person wrote, with no translation), each carrying its own
    reference (`covost:fa_en:<recording>`, `story:<id>:<page>.<n>`, ...) and
    its credit (title, author, translator, links, licence, as each
    collection's terms ask);
  * and, beside them, a `Counts`: how many it took and how many it left out,
    by a reason worded for the second report.

Where the sentences go -- the corpus's own tables, the pair's page, the pack
-- is not here: readers yield, the corpus keeps (docs/words.md, "Sentences
from outside Tatoeba").

NOTHING IS KEPT ON THE DISK BUT WHAT IS TAKEN.  A fetched file goes to a
working folder the caller names, and is deleted once read (`fetched`).

STANDARD LIBRARY ONLY, except CoVoST's Parquet files, which need pyarrow
(lib/runtime.py PACKAGES): `covost.available()` says whether it is there.
"""
import collections
import contextlib
import hashlib
import os
import re
import sys
import unicodedata
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.realpath(__file__))
LIB = os.path.dirname(HERE)
if LIB not in sys.path:
    sys.path.insert(0, LIB)
import download                                   # noqa: E402
import project                                    # noqa: E402
import version                                    # noqa: E402

# Who is asking.  Wikimedia asks every program to name itself and a way to
# reach whoever runs it (its User-Agent policy; a plain agent was refused after
# a few calls on 2026-12-04): the project and its public address, from
# lib/project.py, never a person's name or mail.
UA = project.agent(version.VERSION)
HEADERS = {"User-Agent": UA}


class Refused(Exception):
    """The collection cannot be used as it came: a file whose SHA-256 (or
    size) is not the one written in the code, a server that did not answer,
    a library that is missing.  The message is a sentence for the pair's
    page; the pair is built without this collection."""


Pair = collections.namedtuple("Pair", "src dst ref credit group")
Pair.__doc__ = """A sentence of the language learned (`src`), its translation
into the gloss language (`dst`), a reference unique within the collection
(`ref`), the credit (a dict: `collection`, `licence`, and what the collection
asks to be named) and the GROUP, which says where it ranks among source 1's
pairs (TATOEBA_LEVEL, GLOBAL_VOICES) or, for a Global Voices
pair whose two sides each name a translator, PIVOTED (source 4)."""

Solo = collections.namedtuple("Solo", "text ref credit words")
Solo.__doc__ = """A sentence a person wrote, with no translation (source 5).
`words` is None, or for a treebank's sentence [(form, lemma, upos)], checked
by hand, which stands in for an analyzer when the pack decides whose a form is."""

# The order of groups inside a source (6.8, decided with the owner): a later
# group takes only a place the earlier ones left open, and never displaces one.
TATOEBA_LEVEL = 0     # source 1: CoVoST's pairs and the stories', level with Tatoeba's
GLOBAL_VOICES = 2     # source 1: then Global Voices (2 as the corpora already fetched file it)
PIVOTED = 4           # source 4: a Global Voices pair translated on both sides
# a pair whose STUDIED side is a translation of the other (a0.8.3's rule for CoVoST's translated half, applied to
# Mizan in a0.8.4): after everything written in the language; the same number as corpus.COVOST_TRANSLATED_GROUP
TRANSLATION_STUDIED = 3
SOLO_COMMON_VOICE = 1  # source 5: after Tatoeba's own sentences (0)
SOLO_TREEBANK = 2      # source 5: then the treebanks


class Counts(collections.Counter):
    """How many a reader took and how many it left out, by reason.  The keys
    are the reasons as the second report words them; `taken` is the count of
    what was yielded."""

    def take(self):
        self["taken"] += 1

    def leave(self, reason, n=1):
        self["left out: " + reason] += n

    def note(self, what, n=1):
        self[what] += n

    def left(self):
        return {k[len("left out: "):]: v for k, v in self.items() if k.startswith("left out: ")}


# ------------------------------------------------------------- the fetching
@contextlib.contextmanager
def fetched(url, workdir, name, sha256=None, say=None, progress=None, cancel=None,
            size=None):
    """Fetch one fixed file into `workdir`, check it against `sha256`, yield
    its path, and delete it once read.  A mismatch or a failed fetch is a
    `Refused`, worded for the page."""
    dest = os.path.join(workdir, name)
    try:
        download.fetch(url, dest, say=say, progress=progress, cancel=cancel,
                       sha256=sha256, headers=HEADERS, size=size)
    except download.Mismatch as e:
        raise Refused("%s is not the file this Parseh was written for, so it was not "
                      "used (%s)" % (name, e))
    except download.Cancelled:
        raise
    except (urllib.error.URLError, OSError) as e:
        raise Refused("%s could not be fetched (%s)" % (name, e))
    try:
        yield dest
    finally:
        for p in (dest, download.part_of(dest), download.sidecar_of(dest)):
            try:
                os.unlink(p)
            except FileNotFoundError:
                pass


def get_bytes(url, sha256=None, limit=64 << 20, timeout=60):
    """A small fixed file read whole into memory (a link list, a page's
    wikitext), checked against `sha256` when one is given."""
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read(limit + 1)
    except (urllib.error.URLError, OSError) as e:
        raise Refused("%s could not be fetched (%s)" % (url.rsplit("/", 1)[-1], e))
    if len(data) > limit:
        raise Refused("%s is larger than it should be" % url.rsplit("/", 1)[-1])
    if sha256 and hashlib.sha256(data).hexdigest() != sha256:
        raise Refused("%s is not the file this Parseh was written for, so it was not used"
                      % url.rsplit("/", 1)[-1])
    return data


# ------------------------------------------------------- what a text must be
_SPACE = re.compile(r"\s+")


def clean(text):
    """One line of text, NFC, single spaces, no zero-width noise at the ends."""
    text = unicodedata.normalize("NFC", text or "")
    return _SPACE.sub(" ", text).strip().strip("‌‍﻿").strip()


def _letters(text):
    return [c for c in text if c.isalpha()]


def in_script(code, text, share=0.9):
    """Whether `text` is written in the language's own script: at least
    `share` of its letters are the registry's `chars` (a language written in
    the Latin alphabet has none: then Latin letters).  A sentence with a
    transliteration or another script mixed in is not one to learn from."""
    import languages
    L = languages.get(code)
    letters = _letters(text)
    if not letters:
        return False
    if L.chars:
        rx = re.compile("[%s]" % L.chars)
        own = sum(1 for c in letters if rx.match(c))
    else:
        own = sum(1 for c in letters if "LATIN" in unicodedata.name(c, ""))
    return own >= share * len(letters)


def word_count(code, text):
    """Words as the corpus counts them where the language is spaced; for
    Japanese and Chinese, the characters over two (a rough measure for the
    report only: the pack measures its own way)."""
    import languages
    L = languages.get(code)
    if L.spaced:
        return len([w for w in L.split_words(text) if any(c.isalnum() for c in w)])
    return max(1, len([c for c in text if c.isalnum()]) // 2)


def split_sentences(text):
    """A page's text cut into sentences at . ! ? and their Arabic, Hindi and
    East Asian marks, keeping the mark.  Used only to pair a story's page
    sentence by sentence, where both sides are cut the same way."""
    parts = re.split(r"(?<=[.!?؟۔।。！？])[\"'”»」)]*\s+", text)
    return [p.strip() for p in parts if p.strip()]


_LEAD = re.compile(r"^([.!?؟،۔‏‎\s]+)(.+?)$", re.S)


def rtl_order(code, text):
    """A sentence of a right-to-left language whose closing mark was typed at
    its start (`.هذه ملحوظة مهمة للغاية`, `!یه دونه باشی`): a visual-order
    slip of the editor it was written in, seen in Common Voice's Persian and
    Arabic.  The mark goes back to the end; a direction mark is dropped."""
    import languages
    if not languages.get(code).rtl:
        return text
    m = _LEAD.match(text)
    if not m:
        return text
    mark = re.sub(r"[\s‎‏]", "", m.group(1))
    body = m.group(2).strip()
    if not mark or body[-1:] in ".!?؟۔":
        return body
    return body + mark


# ---------------------------------------------------- the language of a side
# ENGLISH WRITTEN WHERE ANOTHER LANGUAGE SHOULD BE.  A pair in a language of
# the Latin alphabet can have English on both sides (a Catalan Global Voices
# story quoting an English sentence, read by hand on 2026-12-04): the script
# check cannot see it.  These are English words that are no common word of
# the other Latin-alphabet languages Parseh teaches (Catalan, Spanish,
# Italian, French, German, Turkish): `a`, `i`, `in`, `on`, `he`, `has`, `do`,
# `can`, `was`, `will`, `her`, `an`, `am` are, and are not listed.
ENGLISH_ONLY = frozenset("""
the and of to is are were you she it they we this that with for have be not what from by
at would there their which who my your his our been does did these those them its
""".split())
# a side is English when this share of its words, and at least two, are such words
ENGLISH_SHARE = 0.25


def english_share(text):
    words = [w.strip(".,;:!?\"'“”‘’()¿¡«»").lower() for w in text.split()]
    words = [w for w in words if w]
    if not words:
        return 0.0, 0
    n = sum(1 for w in words if w in ENGLISH_ONLY)
    return n / float(len(words)), n


def _latin(code):
    import languages
    try:
        return not languages.get(code.split(".")[0]).chars
    except Exception:                                  # noqa: BLE001 -- an unknown code: no check
        return False


def wrong_language(code, gloss, src, dst):
    """Why this pair is not one to learn from, for its languages, or ''.

    * "English on both sides": the side that should be another language of the
      Latin alphabet reads as English (ENGLISH_ONLY);
    * "the same text on both sides": the two sides are the same words, whatever
      the languages (a sentence left untranslated)."""
    for lang, side in ((code, src), (gloss, dst)):
        if lang != "en" and _latin(lang):
            share, n = english_share(side)
            if n >= 2 and share >= ENGLISH_SHARE:
                return "English on both sides"
    a = {w.strip(".,;:!?\"'“”‘’()¿¡«»").lower() for w in src.split()} - {""}
    b = {w.strip(".,;:!?\"'“”‘’()¿¡«»").lower() for w in dst.split()} - {""}
    if a and b and len(a & b) >= 0.8 * min(len(a), len(b)) and min(len(a), len(b)) >= 2:
        return "the same text on both sides"
    return ""


# -------------------------------------------------------- what the pack shows
# CoVoST's credit, by the side the learner studies (fixes.md 11 credits (a)): in the half of CoVoST whose sentence
# is the language learned (`fa_en` for Persian), the translation beside it is CoVoST's; in the other half (`en_fa`),
# the sentence studied is CoVoST's translation of a Common Voice sentence, which stands beside it.  Before a0.8.3
# every row said the first, the reverse of the truth on 89 % of the Persian pack's sentences.
COVOST_CREDIT = "The translation from CoVoST 2 (Wang, Wu, Pino, 2020), CC0; the sentence from Mozilla Common Voice, CC0"
COVOST_CREDIT_TRANSLATED = ("The sentence is CoVoST 2's translation (Wang, Wu, Pino, 2020), CC0, of the one beside "
                            "it, from Mozilla Common Voice, CC0")


def covost_credit(studied_is_translation):
    return COVOST_CREDIT_TRANSLATED if studied_is_translation else COVOST_CREDIT


def origin_fields(credit):
    """What a sentence's origin carries for the ⓘ sheet, out of a reader's
    credit: {"name", "credit", "link", "link_other", "cite", "licence"},
    each only where it has something to say.  `credit` is one line in the
    words each collection asks for (the brief's 6.1 to 6.7)."""
    c = credit or {}
    coll = c.get("collection", "")
    lic = c.get("licence", "")
    out = {}
    if coll == "CoVoST 2":
        out["name"] = "CoVoST 2"
        out["credit"] = covost_credit(c.get("studied") == "translation")
        out["link"] = c.get("link", "")
    elif coll in ("Global Storybooks", "StoryWeaver"):
        bits = ["“%s”" % c["title"]] if c.get("title") else []
        if c.get("author"):
            bits.append("by %s" % c["author"])
        if c.get("illustrator") and coll == "StoryWeaver":
            bits.append("illustrated by %s" % c["illustrator"])
        if c.get("translator"):
            bits.append("translated by %s" % c["translator"])
        if coll == "StoryWeaver":
            out["name"] = "StoryWeaver"
            tail = ["%s (publisher)" % c["publisher"]] if c.get("publisher") else []
            if c.get("donor"):
                tail.append("donated by %s" % c["donor"])
            tail.append(c.get("platform") or "StoryWeaver")
            if c.get("year"):
                tail.append(str(c["year"]))
            out["credit"] = "%s; %s, %s" % (", ".join(bits), ", ".join(tail), lic)
        else:
            out["name"] = "African Storybook"
            out["credit"] = "%s; African Storybook (Global Storybooks), %s" % (", ".join(bits), lic)
        out["link"] = c.get("link", "")
        out["link_other"] = c.get("link_other", "")
    elif coll == "Global Voices":
        out["name"] = "Global Voices"
        bits = []
        if c.get("title"):
            bits.append("“%s”" % c["title"])
        if c.get("author"):
            bits.append("by %s" % c["author"])
        if c.get("translator"):
            bits.append("translated by %s" % c["translator"])
        other = []
        if c.get("title_other"):
            other.append("“%s”" % c["title_other"])
        if c.get("author_other"):
            other.append("by %s" % c["author_other"])
        if c.get("translator_other"):
            other.append("translated by %s" % c["translator_other"])
        out["credit"] = "%s%s; Global Voices, %s" % (", ".join(bits), (" — " + ", ".join(other)) if other else "", lic)
        out["link"] = c.get("link", "")
        out["link_other"] = c.get("link_other", "")
    elif coll == "Mizan":
        # Mizan names no book per line: the collection, its paper and OPUS, as OPUS's page asks
        out["name"] = "Mizan"
        out["credit"] = "Mizan (Kashefi 2018), %s, from OPUS" % lic
        out["link"] = c.get("link", "")
        out["cite"] = "%s. %s" % (c.get("paper", ""), c.get("thanks", "")) if c.get("thanks") else c.get("paper", "")
    elif coll == "Mozilla Common Voice":
        out["name"] = "Mozilla Common Voice"
        out["credit"] = "Mozilla Common Voice, CC0"
        out["link"] = c.get("link", "")
    elif c.get("paper"):                                # a treebank
        out["name"] = coll
        out["credit"] = "%s (%s), %s" % (coll, c.get("release", ""), lic)
        out["link"] = c.get("link", "")
        out["cite"] = c["paper"]
    else:
        out["name"] = coll
        out["link"] = c.get("link", "")
    if lic:
        out["licence"] = lic
    return {k: v for k, v in out.items() if v}
