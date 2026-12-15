#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Mizan: English novels and their published Persian translations, both ways.

WHAT IT IS (a0.8.4, decided with the owner on 2026-12-15).  "MIZAN: a large
Persian-English parallel corpus" (Kashefi 2018, arXiv 1801.02107): classic
English novels beside their published Persian translations, cut into sentences
and aligned by a machine.  The English is the original, the Persian the
translation.  Licence CC BY 4.0 (the repository's LICENSE.md, read 2026-12-15:
the Creative Commons Attribution 4.0 International Public License, unchanged).

WHERE.  OPUS's copy, release v1, its plain-text (Moses) package, from the
object store OPUS's download page sends to (no login):
`https://object.pouta.csc.fi/OPUS-MIZAN/v1/moses/en-fa.txt.zip`, 59 MB, two
files of one line per sentence (MIZAN.en-fa.en, MIZAN.en-fa.fa: 1,021,597
lines each).  Pinned by its size, the ETag the store gave and its SHA-256
(read 2026-12-15); a file that does not match is refused and deleted.  It is
fetched whole (the store gives it in one answer) and read a line at a time
from inside the zip: never whole into memory; the zip is deleted once read.

WHAT OPUS ASKS (its MIZAN page and the package's README): "Please cite
Kashefi, O. (2018). MIZAN: a large persian-english parallel corpus. Computing
Research Repository, arXiv:1801.02107. ... and also acknoweldge OPUS for
providing this service".  Both are in the credit (CITE, OPUS_THANKS), on the
licences page and in the guide.

WHAT IS TAKEN.  Only Persian with English (fa-en and en-fa).  The alignment is
a machine's and the lines are a novel's, so each check below is counted:
  * empty on either side;
  * a stray mark (checked first): a semicolon written where the original had a
    quotation mark (";My dear Jane! ;");
  * a fragment: an English line that does not begin as a sentence (a capital
    after any opening quotation mark) or does not end as one (. ! ? or …,
    then any closing mark), or a Persian line that ends in a comma, a
    semicolon or a colon (the novels' sentences were cut at those);
  * a side not in its language's script (outside.in_script);
  * the two sides' lengths too far apart (RATIO: Persian words over English
    words, measured over the whole file: 3 % below 0.5, 1 % above 2.5);
  * a side far longer than the Words door draws (MAX_WORDS; the studied side
    is held to the corpus's own range by `fits`);
  * the same studied sentence again ("Yes.", "What?" ... 23,836 repeats of an
    English line).
A Persian line's tatweel (ـ, a stretch of a letter for the page, 59,479 of
them) and its direction marks (U+202A-202E, U+2066-2069, U+200E/F, U+FEFF)
are taken out before anything is checked (`mend`); so is an English line's
quotation mark that opens or closes nothing (`mend_quotes`).

THE CHECKED LIST (a0.8.4, the owner's: "the filter that compares the two
sides' meaning").  A machine's alignment of a novel to its translation pairs
a sentence with the wrong one often (17-18 % of the drawn exercises before
this list).  Each line the checks above keep was given, ONCE, on the computer
Parseh is written on, a score of how far its two sides say the same thing
(LaBSE, a model made for finding translations; the score and the threshold
are in docs/words.md), and its words were checked against the dictionary and
the frequency list (a word run together with the next, "andbelieve",
"رادنبال", or one split in two, "بلر زه").  Only the result ships: KEEP, one
code per line of the file (k kept, m the meaning differs, b a word run
together or split, - never checked), pinned by its size and SHA-256 like the
file itself.  No model is fetched or run on anybody's computer.  A line is
taken only if the list keeps it; the list is read before anything is fetched,
and a list that is not the one pinned is refused.

RANK (owner's rule of a0.8.3 for CoVoST's translated half, applied the same
way): where English is learned the English sentence is the original, level
with Global Voices (group 2); where Persian is learned the studied sentence is
the translation, after everything written in the language
(outside.TRANSLATION_STUDIED, the same group as corpus.COVOST_TRANSLATED_GROUP).
A later group takes only a place the earlier ones left open.  The group is
given at the fetch and kept in the corpus's rows: Mizan has no corpus from
before this rule to mend.

CREDIT, the same for every row (Mizan names no book per line, and none is
invented): Mizan (Kashefi 2018), CC BY 4.0, from OPUS, and the paper.
"""
import gzip
import hashlib
import io
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.realpath(__file__))
if os.path.dirname(HERE) not in sys.path:
    sys.path.insert(0, os.path.dirname(HERE))
import outside                                     # noqa: E402

NAME = "Mizan"
LICENCE = "CC BY 4.0"
RELEASE = "v1"
URL = "https://object.pouta.csc.fi/OPUS-MIZAN/%s/moses/en-fa.txt.zip" % RELEASE
# (size, ETag, SHA-256) of the package, read 2026-12-15 (Last-Modified 27 November 2020)
FILE = (59234779, "ece1b88a3f8d9baf903b43ad44bd6af4",
        "71563b47412bf128553b70811052f0160f626eaaf3855631b5e38f8db64a0dd4")
MEMBERS = {"en": "MIZAN.en-fa.en", "fa": "MIZAN.en-fa.fa"}
LINK = "https://github.com/omidkashefi/Mizan"
OPUS_PAGE = "https://opus.nlpl.eu/legacy/MIZAN.php"
CITE = ("Kashefi, O. (2018). MIZAN: a large persian-english parallel corpus. Computing Research Repository, "
        "arXiv:1801.02107")
OPUS_THANKS = "Thanks to OPUS for providing this service"
CREDIT = "Mizan (Kashefi 2018), CC BY 4.0, from OPUS"

# the checked list: a code per line of the file, made once (see the docstring and docs/words.md)
KEEP = os.path.join(HERE, "mizan-keep.gz")
KEEP_FILE = (205651, "24322fb488b2a13fcf91602bbe1768a44b90a8072abfdf704902ee4b8e149b77")   # (size, SHA-256), written when the list was made
KEEP_LEFT = {"m": "the two sides do not say the same thing",
             "b": "a word run together with the next, or split in two"}
NOT_ON_LIST = "not on Mizan's list of checked lines"

# the Persian side's words over the English side's, outside which a pair is left out
RATIO = (0.5, 2.5)
# either side longer than this many words is no sentence the Words door draws (its ceiling is about 15)
MAX_WORDS = 40


def offered(code, gloss):
    """Persian with English, either way; a variety gets none."""
    return {code, gloss} == {"fa", "en"}


def studied_is_translation(code, gloss):
    """Whether the side learned is the translation: Persian learned (the English is the original)."""
    return offered(code, gloss) and code == "fa"


def group(code, gloss):
    return outside.TRANSLATION_STUDIED if studied_is_translation(code, gloss) else outside.GLOBAL_VOICES


def credit():
    return {"collection": NAME, "licence": LICENCE, "link": LINK, "paper": CITE, "thanks": OPUS_THANKS,
            "opus": OPUS_PAGE}


# ------------------------------------------------------------ one line
_MARKS = re.compile("[ـ‎‏‪-‮⁦-⁩﻿]")


def mend(text):
    """A line without tatweel and direction marks, cleaned (outside.clean)."""
    return outside.clean(_MARKS.sub("", text or ""))


_QUOTE_OPENS = re.compile(r"(?:^|(?<=\s))'(?=\S)")
_QUOTE_CLOSES = re.compile(r"(?<=[^\s])'(?=\s|$|[,.;:!?)])")


def mend_quotes(text):
    """An English line without a quotation mark that opens or closes nothing at its start or end."""
    t = text
    if t.count('"') % 2:
        if t.startswith('"'):
            t = t[1:].lstrip()
        elif t.endswith('"'):
            t = t[:-1].rstrip()
    inner = re.sub(r"(?<=\w)'(?=\w)", "", t)                 # can't, Gian'Battista
    inner = re.sub(r"(?<=s)'(?=\s|$|[,.;:!?])", "", inner)      # the boys' book
    opens, closes = len(_QUOTE_OPENS.findall(inner)), len(_QUOTE_CLOSES.findall(inner))
    if opens > closes and t.startswith("'"):
        t = t[1:].lstrip()
    elif closes > opens and t.endswith("'") and len(t) > 1 and t[-2] in ".!?…":
        t = t[:-1].rstrip()
    return t


def keep_codes(path=None, pin=None):
    """The checked list: a code per line of the file (str, line n at [n-1]); outside.Refused if it is not the one
    pinned."""
    path, (size, sha) = path or KEEP, pin or KEEP_FILE
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        raise outside.Refused("Mizan's list of checked lines is missing from this Parseh, so Mizan was not used")
    if len(data) != size or hashlib.sha256(data).hexdigest() != sha:
        raise outside.Refused("Mizan's list of checked lines is not the list this Parseh was written for, so "
                              "Mizan was not used")
    lines = gzip.decompress(data).decode("ascii").split("\n")
    return "".join(l for l in lines if l and not l.startswith("#"))


_OPEN = "\"'“‘«(["
_CLOSE = "\"'”’»)]"
_STRAY = re.compile(r"(^|\s);|;(?=\S)")
_PERSIAN_CUT = (",", ";", ":", "،", "؛")


def whole_english(text):
    """Whether an English line begins and ends as a sentence."""
    head = text.lstrip(_OPEN).lstrip()
    tail = text.rstrip(_CLOSE).rstrip()
    if not head or not (head[0].isupper() or head[0].isdigit()):
        return False
    return tail.endswith((".", "!", "?", "…"))


def cut_persian(text):
    """Whether a Persian line ends in a comma, a semicolon or a colon."""
    return text.rstrip(_CLOSE).rstrip().endswith(_PERSIAN_CUT)


def _words(text):
    return len(text.split())


# ------------------------------------------------------------ the reader
def pairs(code, gloss, lines, counts=None, fits=None, keep=None):
    """Yield outside.Pair from `lines` [(english line, persian line)] in the file's order, every check done.
    `fits(text)`: the corpus's length range for the side learned; `keep`: the checked list's codes (keep_codes;
    None in a test of the other checks only)."""
    counts = counts if counts is not None else outside.Counts()
    if not offered(code, gloss):
        return
    grp, cred, seen = group(code, gloss), credit(), set()
    for n, (en, fa) in enumerate(lines, 1):
        counts.note("lines read")
        en, fa = mend_quotes(mend(en)), mend(fa)
        if not en or not fa:
            counts.leave("empty")
            continue
        if _STRAY.search(en) or _STRAY.search(fa):
            counts.leave("a semicolon where a quotation mark was")
            continue
        if not whole_english(en) or cut_persian(fa):
            counts.leave("a fragment, not a whole sentence")
            continue
        if not outside.in_script("en", en) or not outside.in_script("fa", fa):
            counts.leave("not in the language's script")
            continue
        ne, nf = _words(en), _words(fa)
        if ne > MAX_WORDS or nf > MAX_WORDS:
            counts.leave("far longer than the Words door draws")
            continue
        if not RATIO[0] <= nf / float(ne) <= RATIO[1]:
            counts.leave("the two sides' lengths too far apart")
            continue
        if keep is not None:
            c = keep[n - 1] if n <= len(keep) else "-"
            if c != "k":
                counts.leave(KEEP_LEFT.get(c, NOT_ON_LIST))
                continue
        src, dst = (fa, en) if code == "fa" else (en, fa)
        if fits is not None and not fits(src):
            counts.leave("outside the length range")
            continue
        key = hash(src)
        if key in seen:
            counts.leave("the same sentence again")
            continue
        seen.add(key)
        counts.take()
        yield outside.Pair(src, dst, "mizan:%d" % n, cred, grp)


def read_zip(path):
    """[(english line, persian line)] of the package at `path`, a line at a time."""
    with zipfile.ZipFile(path) as zf:
        with zf.open(MEMBERS["en"]) as a, zf.open(MEMBERS["fa"]) as b:
            ta = io.TextIOWrapper(a, encoding="utf-8", errors="replace", newline="\n")
            tb = io.TextIOWrapper(b, encoding="utf-8", errors="replace", newline="\n")
            for en, fa in zip(ta, tb):
                yield en.rstrip("\n"), fa.rstrip("\n")


def fetch_pairs(code, gloss, workdir, counts=None, say=None, cancel=None, fits=None, meter=None):
    """The network side: the package from OPUS's store, checked, read, deleted."""
    if not offered(code, gloss):
        return
    keep = keep_codes()                       # before anything is fetched: a wrong list fetches nothing
    size, _etag, sha = FILE
    with outside.fetched(URL, workdir, "mizan-en-fa.txt.zip", sha256=sha, say=say, cancel=cancel,
                         size=size) as p:
        if os.path.getsize(p) != size:
            raise outside.Refused("mizan-en-fa.txt.zip is not the file this Parseh was written for, so it was "
                                  "not used (its size)")
        if meter is not None:
            meter["en-fa.txt.zip"] = {"bytes": size, "calls": 1}
        try:
            yield from pairs(code, gloss, read_zip(p), counts, fits, keep=keep)
        except (zipfile.BadZipFile, KeyError) as e:
            raise outside.Refused("mizan-en-fa.txt.zip could not be read (%s)" % e)
