#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build one parallel corpus: sentences somebody has already translated.

    python3 lib/getcorpus.py                  what is installed
    python3 lib/getcorpus.py fa               Persian, glossed in English
    python3 lib/getcorpus.py fa it            Persian, glossed in Italian
    python3 lib/getcorpus.py --all            every language, glossed in English

THE SOURCE IS TATOEBA, whose sentences are written and translated by people
and released under CC BY 2.0 FR.  It is the same arrangement as the
dictionary: somebody else's work, downloaded once, kept in one file per
language pair under `corpus/`, and never shipped with the toolbox.  Nothing
here is required, nothing is sent anywhere, and a language with no corpus is
read exactly as it is read today.

WHAT IS DOWNLOADED, and why it is three files.  Tatoeba exports sentences per
language and the LINKS between them separately, because a sentence may be
translated into thirty languages and is stored once.  So a Persian-English
corpus is `pes_sentences_detailed`, `eng_sentences_detailed` and
`pes-eng_links` -- and only the English sentences the links actually name are
kept, which is why the 35 MB English export does not become 35 MB of Persian
corpus.  The DETAILED exports (since a0.8.0) are the plain ones plus each
sentence's author and dates: CC BY asks that a sentence shown be credited,
and the Words door shows its number and author (corpus.DB_FORMAT 2).

A PAIR TATOEBA LINKS TOO RARELY is also linked through a third language
(Persian -> French -> English), below PIVOT_BELOW direct pairs: two more
links exports and the middle language's sentences for each of at most two
middles.  Those pairs are kept in their own table, which only the Words door
reads (lib/corpus.py says why).

THE INDEX IS BUILT HERE, not asked for at read time.  Two tables: which
sentences hold which word, and how many sentences hold each word.  The
second is what makes a match mean anything (lib/corpus.py weights by it),
and it is a count, so it costs one pass and no judgement.
"""
import argparse
import bz2
import io
import os
import sys
import time
import urllib.error

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import corpus                                                 # noqa: E402
import languages                                              # noqa: E402
import lookup                                                 # noqa: E402
import version                                                # noqa: E402  who is asking: UA
import project        # noqa: E402  where Parseh lives, for the line a download introduces itself with: UA
import download       # noqa: E402  resumable, stoppable, and says how far

SOURCE = "Tatoeba (tatoeba.org)"
LICENCE = "CC BY 2.0 FR"
BASE = "https://downloads.tatoeba.org/exports/per_language"
UA = project.agent(version.VERSION)

# WHAT A CORPUS COSTS, MEASURED: (its three exports' download, the built
# corpus), in bytes, for the pairs somebody has built.  Read by plan(), so
# the Reading help page can say how big before anybody presses a button.
# The built sizes are the corpora built on 2026-09-24 (and docs/languages.md's
# Spanish-English, 83 MB); the downloads were read from Tatoeba's own
# Content-Length on 2026-09-25 -- the English export alone is 25 MB, which is
# why every pair with English costs at least that to fetch, however few
# sentences it keeps (Persian-English: 25 MB fetched, 3 MB kept).  Tatoeba
# re-exports every week and grows, so these are "about".  A pair not here is
# asked: plan() reads the three sizes from Tatoeba before anything is
# fetched.
#
# THE DETAILED EXPORTS (a0.8.0) ARE BIGGER: read again on 2026-12-03, English
# 35.0 MB against 25.0 plain, Italian 15.0 against 9.7, Turkish 13.5 against
# 8.6.  The downloads below are those Content-Lengths summed; FA-EN ALSO
# PIVOTS (PIVOT_MEASURED: through German and French, 39.0 MB more: their two
# links exports to English and their sentences).  The built sizes marked
# "2026-12-03" were built then from these exports; the others are the
# format-1 sizes scaled by what format 2 added to Italian-English (182.6 MB
# to 201.9, 1.106 times), an estimate, said as one.
MEASURED = {
    ("it", "en"): (53_900_000, 201_900_000),     # built 2026-12-03
    ("en", "it"): (53_900_000, 197_500_000),     # scaled from it-en
    ("tr", "en"): (52_700_000, 211_600_000),     # scaled from it-en
    ("fa", "en"): (74_800_000, 6_300_000),       # built 2026-12-03, 6 973 of its pairs pivoted
    ("es", "en"): (None, 91_800_000),            # scaled from it-en
    # a variety's (below), built 2026-11-22: the English export (35.0 MB
    # detailed) and the dialect's own few kilobytes; not pivoted, because no
    # middle language links enough of a dialect's sentences (PIVOT_MIN_BYTES)
    ("ar.egy", "en"): (35_045_000, 475_000),     # scaled from it-en
    ("ar.lev", "en"): (35_020_000, 136_000),     # scaled from it-en
}

# BELOW THIS MANY DIRECT PAIRS A CORPUS IS PIVOTED (docs/words.md: Persian-
# English has about 8 500 and needs it, Italian-English 720 000 and does
# not).  Counted on the links export, before the sentences are read: a link
# whose sentence turns out too long is lost later, so this is the count's
# upper bound, which errs towards not pivoting.
PIVOT_BELOW = 50_000
# the middle languages a pivot may go through, in order of preference when
# Tatoeba cannot be asked which links more; at most PIVOT_MAX of them, never
# either side of the pair
PIVOTS = ("eng", "fra", "deu", "spa", "por", "rus", "ita", "jpn")
PIVOT_MAX = 2
# A MIDDLE IS WORTH ITS ~20 MB ONLY IF IT LINKS ENOUGH SENTENCES: a links
# export is about 6 bytes a link (Persian-German 68 KB for 10 242 links), so
# 4 KB is some 600 -- Persian-Spanish's 237 and Egyptian Arabic's every
# middle (under 1 KB) are not.
PIVOT_MIN_BYTES = 4000
# what plan() predicts for a pair whose links export it can size but not
# read: about 6 bytes a link (Italian-English 3.8 MB for 720 000 pairs is
# 5.3, Persian-English 53 KB for 8 518 is 6.3)
LINK_BYTES = 6
# the middles a MEASURED pair is pivoted through (asked of Tatoeba on
# 2026-12-03: Persian links 10 242 sentences to German, 1 987 to French)
PIVOT_MEASURED = {("fa", "en"): ("deu", "fra")}
# (English-Persian, the same sentences from the other side, takes the same two: _middles)

# A VARIETY'S SENTENCES (Arabic's dialects): Tatoeba files a dialect under its
# own ISO code, the same codes kaikki does (the registry's `kaikki` rows:
# arz, ajp and apc, afb and acw, ary), so a variety's corpus is built from
# each of its codes' exports and kept as corpus/ar.egy-en.db.  Only sentences
# in the language's own script are kept: Tatoeba's Levantine is half Arabizi
# (`Ma b7ebb 2Alis.`), which Parseh does not read.
#
# HOW MANY THERE ARE, built 2026-11-22 from Tatoeba's exports: sentence pairs
# in Arabic script with an English translation, per variety (Egyptian 1 338
# sentences, Levantine 250 + 38, Gulf 80, Moroccan 66; a sentence translated
# twice is two pairs).  A variety is OFFERED on the reading help when it has
# at least VARIETY_FLOOR of them --
# below that, the 25 MB English export is fetched for a few dozen sentences,
# and the chance that a dialect word of a book is among them is small; the
# panel says plainly that there are none yet instead.  Tatoeba grows: count
# again at each release (docs/lang/ar.md says how).
VARIETY_PAIRS = {("ar.egy", "en"): 1399, ("ar.lev", "en"): 321,
                 ("ar.gulf", "en"): 81, ("ar.mor", "en"): 76}
VARIETY_FLOOR = 100
VARIETY_COUNTED = "2026-11-22"


def offered(key, gloss="en"):
    """Is the corpus of a variety (`ar.egy`) glossed in `gloss` worth a
    download -- one Tatoeba has VARIETY_FLOOR sentence pairs of or more?
    -> (bool, the count or None when never counted)."""
    n = VARIETY_PAIRS.get((key, gloss))
    return (n is not None and n >= VARIETY_FLOOR), n

# NO CORPUS MEASURED BUILT BIGGER THAN ABOUT FIVE TIMES ITS DOWNLOAD
# (Italian-English 4.8, Turkish-English 5.1: the exports are bzip2, and the
# index adds a row per word of every sentence kept).  A pair whose size is
# not in MEASURED is given room for six times its download before the build
# starts -- a bound, stated as one, not a measurement.
BOUND = 6

# A sentence longer than this is not an illustration of a chunk, it is a
# paragraph; and the index it would add is mostly common words.
MAX_LEN = 300


def _url(iso, name):
    return "%s/%s/%s" % (BASE, iso, name)


def _fetch(url, dest, say=print, progress=None, cancel=None, missing_ok=False):
    """Download to `dest`, reporting as it goes.  The files are kilobytes
    to 25 MB, and the three of a pair used to be fetched whole each time;
    now lib/download.py resumes whichever of them a dropped line or Stop
    cut short, and `dest` is only ever a whole file -- which is what lets
    build() trust one it finds already here.  `missing_ok`: a file Tatoeba
    has not (one of a variety's codes with no sentences yet, Hijazi's acw)
    is said and skipped -> False."""
    say("    %s" % url.rsplit("/", 1)[-1])
    try:
        download.fetch(url, dest, say=say, progress=progress, cancel=cancel,
                       headers={"User-Agent": UA})
    except urllib.error.HTTPError as e:
        if e.code == 404 and missing_ok:
            say("    Tatoeba has none: skipped")
            return False
        if e.code == 404:
            raise SystemExit(
                "getcorpus: Tatoeba has no %s.\n"
                "  It keys its exports by ISO 639-3, which the registry holds "
                "as `iso3`." % url.rsplit("/", 1)[-1])
        raise SystemExit("getcorpus: could not download (%s)" % e)
    except OSError as e:
        raise SystemExit("getcorpus: could not download (%s).  What came is "
                         "kept: the next try carries on from there." % e)


def _lines(path, at=None):
    """The lines of a bzip2 export, telling `at` (a fraction, 0 to 1) how
    much of the FILE has been read -- the compressed bytes, the one count
    known before reading starts."""
    size = float(os.path.getsize(path) or 1)
    with io.open(path, "rb") as raw, \
            bz2.open(raw, "rt", encoding="utf-8", errors="replace") as f:
        for i, line in enumerate(f):
            if at is not None and i % 1000 == 0:
                at(raw.tell() / size)
            yield line


def _sentences(path, want=None, at=None, written=None):
    """{id: (text, author)} out of a Tatoeba sentences export, keeping only
    `want` (and, given `written`, a compiled pattern, only sentences it finds
    a letter of: a variety's sentences in its language's own script).

    The English export is a million and a half sentences and the links name
    a few thousand of them; reading the whole file is unavoidable but
    keeping the whole file is not.

    THE DETAILED EXPORT'S COLUMNS are id, lang, text, username, added,
    modified; Tatoeba writes `\\N` for an author it no longer names (an
    account deleted), kept as ''.  A plain export (three columns) reads too,
    with no authors: a test's fixture, or Tatoeba changing its mind.
    """
    out = {}
    for line in _lines(path, at):
        parts = line.rstrip("\n").split("\t")
        if len(parts) < 3:
            continue
        sid = parts[0]
        if want is not None and sid not in want:
            continue
        text = parts[2].strip()
        if written is not None and not written.search(text):
            continue
        if text and len(text) <= MAX_LEN:
            by = parts[3].strip() if len(parts) > 3 else ""
            out[sid] = (text, "" if by == "\\N" else by)
    return out


def _script_of(L):
    """A variety's sentences are kept only in its language's letters (the
    registry's `chars`): None for a language, whose exports are read whole
    as they always were."""
    if not L.variety or not L.chars:
        return None
    import re
    return re.compile("[%s]" % L.chars.replace("\\u200C", ""))


def _links(path, at=None, want=None):
    """[(src id, dst id)] out of a Tatoeba links export -- only those whose
    src id is in `want`, when given: French-English links four hundred
    thousand sentences, of which a pivot needs the few that Persian names."""
    out = []
    for line in _lines(path, at):
        parts = line.rstrip("\n").split("\t")
        if len(parts) >= 2 and parts[0] and parts[1]:
            if want is None or parts[0] in want:
                out.append((parts[0], parts[1]))
    return out


def _number(sid):
    """Tatoeba's sentence number as an int (None for anything else)."""
    try:
        return int(sid)
    except (TypeError, ValueError):
        return None


def _known(code, what):
    """The registry's language, or a refusal naming what it does not know.

    NOT get_or_default.  That one answers Persian for anything it does not
    recognise, which is right for a book written before languages were
    declared and wrong here: `getcorpus.py it pt` means Italian glossed in
    Portuguese, and it quietly downloaded Persian instead, built
    `corpus/it-fa.db`, and reported it built -- a file whose name is a claim
    about what is in it.  Refused here, where the build begins, so that the
    button on the reading-help page is answered the same as the command
    line.

    A VARIETY IS KNOWN BY ITS KEY (`ar.egy`, lib/languages.py) as the
    language and never as the gloss: a dialect's sentences are glossed in a
    language, not the other way round."""
    key = (code or "").strip().lower()
    L = languages.LANGS.get(key)
    if L is None and what == "language" and corpus.is_variety(key):
        L = languages.get(key)
    if L is None:
        raise SystemExit("getcorpus: %r is not a language Parseh knows (%s): "
                         "the %s was not understood, and nothing was built"
                         % (code, ", ".join(languages.CODES), what))
    return L


def _isos(L):
    """The codes Tatoeba files a language's sentences under: its `iso3`, or
    for a variety each of its own (the registry's `kaikki` rows: Levantine
    is ajp and apc)."""
    if L.variety:
        v = L.variety_of(L.variety) or {}
        return [c for _n, c in v.get("kaikki") or []]
    return [L.iso3]


def _files(L, G):
    """The exports a pair is built from, as (iso3 folder, name): for each of
    the language's codes its links and its sentences, then the gloss
    language's sentences -- three for a language, five for Levantine."""
    out = []
    for iso in _isos(L):
        out += [(iso, "%s-%s_links.tsv.bz2" % (iso, G.iso3)),
                (iso, "%s_sentences_detailed.tsv.bz2" % iso)]
    return out + [(G.iso3, "%s_sentences_detailed.tsv.bz2" % G.iso3)]


def _candidates(L, G):
    """The middle languages a pivot of this pair could go through: PIVOTS
    less either side."""
    sides = set(_isos(L)) | {G.iso3}
    return [m for m in PIVOTS if m not in sides]


def _pivot_files(L, G, middles):
    """The exports pivoting through `middles` adds, as (iso3 folder, name):
    for each middle the language's links to it (one per code of a variety),
    its links to the gloss language, and its sentences."""
    out = []
    for m in middles:
        for iso in _isos(L):
            out.append((iso, "%s-%s_links.tsv.bz2" % (iso, m)))
        out += [(m, "%s-%s_links.tsv.bz2" % (m, G.iso3)),
                (m, "%s_sentences_detailed.tsv.bz2" % m)]
    return out


def _middles(L, G, probe=True):
    """The (at most PIVOT_MAX) middles worth pivoting through: those that
    link most, asked of Tatoeba (two HEADs each) -- one with no export, or
    one too small to be worth its sentences (PIVOT_MIN_BYTES), is left out.
    Unasked (`probe` False, or Tatoeba not answering), PIVOTS' own order:
    the build then skips a middle Tatoeba has nothing for.

    A PIVOTED PAIR NEEDS BOTH LEGS, so a middle links as much as its
    thinner one: the language's links to it and its links to the gloss
    language.  Sized by the first leg alone, English-Persian went through
    Russian and Italian (English links millions of sentences to each; 364
    pivoted pairs) while Persian-English, the same sentences read from the
    other side, went through German and French (6,973): Persian links 68 KB
    to German, 2 KB to Russian.  So a pair and its reverse take the same
    middles."""
    cands = _candidates(L, G)
    if not probe:
        return cands[:PIVOT_MAX], False
    sized = []
    for k, m in enumerate(cands):
        n = [download.probe(_url(iso, "%s-%s_links.tsv.bz2" % (iso, m)),
                            {"User-Agent": UA}) for iso in _isos(L)]
        if not any(x is not None for x in n):
            continue
        to_g = download.probe(_url(m, "%s-%s_links.tsv.bz2" % (m, G.iso3)), {"User-Agent": UA})
        if to_g is not None:
            sized.append((-min(sum(x or 0 for x in n), to_g), k, m))
    if not sized:
        return cands[:PIVOT_MAX], False
    sized.sort()
    return [m for neg, _k, m in sized if -neg >= PIVOT_MIN_BYTES][:PIVOT_MAX], True


def _download_dir():
    return os.path.join(corpus.CORPUS_DIR, "_dl")


def plan(code, gloss="en", keep=False, *, probe=True):
    """What building this corpus will cost, before anything is fetched:
    lib/download.py's plan() shape.  The same arguments as build(), and
    `probe=False` for an answer that sends nothing anywhere.

    THE DOWNLOAD IS THE THREE EXPORTS, less any already here (a whole one
    is reused, a cut one resumed); the peak is what is still to come plus
    the corpus built beside the old one; the exports are deleted after,
    unless `keep`.  A pair MEASURED does not ask Tatoeba; any other asks
    for the three sizes, and is given room for BOUND times them.

    A PAIR THAT WILL BE PIVOTED says so in its size: MEASURED's already
    hold the middles' exports (PIVOT_MEASURED names them); any other pair
    whose links export is small enough to mean fewer than PIVOT_BELOW pairs
    (LINK_BYTES a link) asks for the middles' sizes too."""
    L = _known(code, "language")
    G = _known(gloss, "gloss language")
    dl, kept = MEASURED.get((L.key, G.code), (None, None))
    measured = dl is not None
    have, sizes = 0, []

    def count(files, ask):
        nonlocal have
        for iso, name in files:
            dest = os.path.join(_download_dir(), name)
            if os.path.isfile(dest):
                sizes.append(os.path.getsize(dest))
                have += sizes[-1]
            else:
                have += download.leftover(dest)
                sizes.append(download.probe(_url(iso, name), {"User-Agent": UA})
                             if ask else None)

    count(_files(L, G), probe and not measured)
    if measured:
        count(_pivot_files(L, G, PIVOT_MEASURED.get((L.key, G.code), ())), False)
    elif probe:
        links = [x for x, (_i, n) in zip(sizes, _files(L, G)) if "_links" in n]
        if links and None not in links and sum(links) < PIVOT_BELOW * LINK_BYTES:
            middles, _asked = _middles(L, G)
            count(_pivot_files(L, G, middles), True)
    if not measured:
        dl = None if None in sizes else sum(sizes)
    peak = None
    if dl is not None:
        built = kept if kept is not None else BOUND * dl
        peak = max(dl - have, 0) + built
        if keep and kept is not None:
            kept += dl
    return download.plan(dl, measured=measured, kept=kept, have=have,
                         peak=peak)


def discard(code, gloss="en"):
    """Throw away this pair's three exports, cut short or whole, left by a
    build that was stopped.  Returns the bytes freed; the corpus itself is
    untouched.  (The gloss language's export is shared by every pair glossed
    in it: another pair that wants it fetches it again.)"""
    L = _known(code, "language")
    G = _known(gloss, "gloss language")
    freed = 0
    # every middle a pivot might have fetched, not only the ones it chose:
    # which those were is not remembered, and a stopped build's are here
    for _iso, name in _files(L, G) + _pivot_files(L, G, _candidates(L, G)):
        dest = os.path.join(_download_dir(), name)
        with download.lock(dest):
            freed += download.leftover(dest)
            download.discard(dest)
            if os.path.isfile(dest):
                freed += os.path.getsize(dest)
                os.unlink(dest)
    return freed


# HOW A BUILD'S TIME DIVIDES, for the bar: the links, the language's
# sentences and the gloss language's are read, then the pairs and their index
# are written.  Reading goes at the pace of the exports' own bytes; writing at
# the pace of the pairs, which are about as many as the links export is big.
# Measured on Italian-English (2026-09-25): the three exports (38 MB) read in
# 5.1 s, 720 543 pairs written in 9.2 s, from a links export of 3.8 MB -- so
# writing weighs about 18 times its links export's bytes.  Persian-English is
# the other way about: 25 MB to read, 8 454 pairs to write.
WRITE_WEIGHT = 18


def _shares(f_src, f_dst, f_links):
    """Each step's share of the build's bar, from the exports' sizes (the
    language's sentences and its links may each be several files: a
    variety's codes): its sentences read, the gloss language's read, and
    the pairs written.  (The links are read before the bar, to know whether
    to pivot; a pivot's middles are read while their bar is the download's.)"""
    def size(f):
        return sum(os.path.getsize(x) for x in f) if isinstance(f, (list, tuple)) else os.path.getsize(f)
    w = [size(f_src), size(f_dst), WRITE_WEIGHT * size(f_links)]
    whole = float(sum(w) or 1)
    return [x / whole for x in w]


def build(code, gloss="en", keep=False, say=print, progress=None,
          cancel=None):
    """Download and build corpus/<code>-<gloss>.db.  Returns the pair count.

    `progress(done, total, phase)` hears the three downloads as one bar
    ("download") and then the build ("build"); `cancel` stops either, as
    download.Cancelled: a cut download is kept to be resumed, a whole one
    kept to be reused, and a half-built corpus removed.
    """
    L = _known(code, "language")
    G = _known(gloss, "gloss language")
    if not L.iso3 or not G.iso3:
        raise SystemExit("getcorpus: %s or %s has no `iso3` in the registry"
                         % (L.code, G.code))
    if L.code == G.code:
        raise SystemExit("getcorpus: a language glossed in itself has nothing "
                         "to translate")
    # A LANGUAGE WITH NO WORD SEPARATOR NEEDS ITS DICTIONARY FIRST.  The index
    # is per word, and finding the words of 我喜欢喝茶 means cutting it, which
    # only the dictionary's own word list can do (lib/corpus.words_of ->
    # lookup._segment).  Without one every sentence indexes zero words and the
    # corpus is built, reported as built, and can never match anything --
    # which is what happened to Chinese the first time.  Better to refuse and
    # say what is missing.
    if not L.spaced and not lookup.available(L.code):
        raise SystemExit(
            "getcorpus: %s is written without spaces between its words, so a\n"
            "  corpus of it has to be cut into words before it can be indexed,\n"
            "  and the dictionary's own word list is what cuts it.  Get the\n"
            "  %s dictionary first (Settings, Reading help), then this."
            % (L.name, L.name))
    os.makedirs(corpus.CORPUS_DIR, exist_ok=True)
    db = corpus.path_for(L.key, G.code)
    tmp = _download_dir()
    os.makedirs(tmp, exist_ok=True)
    got = []
    files = _files(L, G)

    # ONE BAR FOR THE DOWNLOADS, which needs their sizes before the first
    # starts: asked of Tatoeba (a HEAD each, no body) only when somebody is
    # watching a bar.  Where one does not say, each file reports its own bar
    # instead of one bar guessing.
    sizes = {}

    def ask_sizes(which):
        if progress is None:
            return None
        for iso, name in which:
            dest = os.path.join(tmp, name)
            sizes[name] = (os.path.getsize(dest) if os.path.isfile(dest) else
                           download.probe(_url(iso, name), {"User-Agent": UA}))
        got_sizes = [sizes[n] for _i, n in which]
        return sum(got_sizes) if got_sizes and None not in got_sizes else None

    whole = [ask_sizes(files)]
    before = [0]

    def grab(iso, name, missing_ok=False):
        dest = os.path.join(tmp, name)
        with download.lock(dest):         # another pair may be fetching it
            if os.path.isfile(dest):
                say("    already here: %s" % name)
            elif _fetch(_url(iso, name), dest, say,
                        progress=download.shifted(progress, before[0], whole[0]),
                        cancel=cancel, missing_ok=missing_ok) is False:
                return None
        before[0] += sizes.get(name) or 0
        got.append(dest)
        return dest

    say("  %s glossed in %s, from %s" % (L.variety_name or L.name, G.name, SOURCE))
    # a variety's codes may be missing at Tatoeba (Hijazi has no sentences
    # yet): each is skipped, and the variety is built from those it has
    fetched = [grab(iso, name, missing_ok=bool(L.variety) and k < len(files) - 1)
               for k, (iso, name) in enumerate(files)]
    f_dst = fetched[-1]
    mine = [(fetched[k], fetched[k + 1]) for k in range(0, len(fetched) - 1, 2)
            if fetched[k] and fetched[k + 1]]
    if not mine:
        raise SystemExit("getcorpus: Tatoeba has no %s sentences glossed in %s"
                         % (L.variety_name or L.name, G.name))
    f_links = [a for a, _b in mine]
    f_srcs = [b for _a, b in mine]

    # THE LINKS ARE READ BEFORE ANYTHING ELSE because how many there are
    # decides whether the pair is pivoted, and so what else to download.  They
    # are the small export (Italian-English's 3.8 MB is read in half a second).
    say("  reading the links")
    links = []
    for f in f_links:
        links += _links(f)
        download.check(cancel)
    if not links:
        say("  Tatoeba has no %s-%s pairs at all." % ("+".join(_isos(L)), G.iso3))
    direct = {a for a, _b in links}

    # THE PIVOT, for a pair too thin to teach from.  Its downloads are the
    # bar's second fill; a middle Tatoeba has nothing for is skipped.
    paths, vias, mid_text = [], [], {}
    if len(links) < PIVOT_BELOW:
        middles, _asked = _middles(L, G)
        if middles:
            say("  fewer than %d pairs: linking through %s too"
                % (PIVOT_BELOW, ", ".join(middles)))
        for m in middles:
            mfiles = _pivot_files(L, G, [m])
            before[0] = 0
            whole[0] = ask_sizes(mfiles)
            have = [grab(iso, name, missing_ok=True) for iso, name in mfiles]
            if None in have:
                continue
            *f_sm, f_mg, f_ms = have
            # the language's sentences with no direct translation, and the
            # middle sentences they are linked to
            sm = []
            for f in f_sm:
                sm += [(a, x) for a, x in _links(f) if a not in direct]
            mg = {}
            for x, d in _links(f_mg, want={x for _a, x in sm}):
                mg.setdefault(x, []).append(d)
            mids = _sentences(f_ms, want=set(mg))
            download.check(cancel)
            for a, x in sm:
                if x in mids:
                    paths += [(a, m, x, d) for d in mg[x]]
                    mid_text[(m, x)] = mids[x]          # (text, author)
            vias.append(m)

    src_want = direct | {a for a, _m, _x, _d in paths}
    dst_want = {b for _a, b in links} | {d for _a, _m, _x, d in paths}

    meter = download.Meter(progress, cancel)
    step, at = [], 0.0
    for share in _shares(f_srcs, f_dst, f_links):
        step.append(meter.share(at, at + share))
        at += share
    written = _script_of(L)
    src = {}
    for k, f in enumerate(f_srcs):
        say("  reading %s (%d wanted)" % (os.path.basename(f), len(src_want)))
        src.update(_sentences(f, src_want, step[0] if len(f_srcs) == 1 else None,
                              written=written))
        step[0]((k + 1) / float(len(f_srcs)))
    say("  reading %s (%d wanted)" % (os.path.basename(f_dst), len(dst_want)))
    dst = _sentences(f_dst, dst_want, step[1])

    # BUILT BESIDE THE OLD ONE AND MOVED OVER IT, for the reason getdict.py
    # does it: a download that fails halfway must not cost somebody the
    # corpus they already had.
    part = db + ".part"
    say("  building %s" % os.path.relpath(db, ROOT))
    c = corpus.create(part)
    try:
        n = seen_pairs = 0
        df = {}
        t0 = time.time()
        done = set()
        every = float(len(links) + len(paths) or 1)
        for i, (a, b) in enumerate(links):
            if i % 1000 == 0:
                step[2](i / every)
            s, d = src.get(a), dst.get(b)
            if not s or not d:
                continue
            key = (s[0], d[0])
            if key in done:                 # the same pair reached twice
                continue
            done.add(key)
            cur = c.execute("INSERT INTO pair (src, dst, src_no, dst_no, src_by, dst_by)"
                            " VALUES (?,?,?,?,?,?)",
                            (s[0], d[0], _number(a), _number(b), s[1], d[1]))
            pid = cur.lastrowid
            words = corpus.words_of(L.code, s[0])
            if words:
                c.executemany("INSERT INTO tok (word, pair_id) VALUES (?,?)",
                              [(w, pid) for w in words])
                for w in words:
                    df[w] = df.get(w, 0) + 1
            n += 1
            seen_pairs += 1
            if n % 20000 == 0:
                say("    %d pairs (%.0fs)" % (n, time.time() - t0))
        # ONE ROW A SENTENCE AND TRANSLATION, however many routes reached it:
        # the first route (the middle linking most) is the one named, and
        # `routes` counts the middles that agree.  `df` is left the direct
        # pairs' own, since it is what the reading help weighs by.
        piv = {}
        for a, m, x, b in paths:
            s, d = src.get(a), dst.get(b)
            if not s or not d or (s[0], d[0]) in done:
                continue
            row = piv.get((s[0], d[0]))
            if row is None:
                piv[(s[0], d[0])] = row = [a, b, s, d, m, x, set()]
            row[6].add(m)
        for i, ((st, dt), (a, b, s, d, m, x, ms)) in enumerate(piv.items()):
            if i % 1000 == 0:
                step[2]((len(links) + i) / every)
            cur = c.execute(
                "INSERT INTO pivot (src, dst, src_no, dst_no, src_by, dst_by, via, mid,"
                " mid_no, routes, mid_by) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (st, dt, _number(a), _number(b), s[1], d[1], m,
                 mid_text[(m, x)][0], _number(x), len(ms), mid_text[(m, x)][1]))
            words = corpus.words_of(L.code, st)
            if words:
                c.executemany("INSERT INTO ptok (word, pivot_id) VALUES (?,?)",
                              [(w, cur.lastrowid) for w in words])
        c.executemany("INSERT INTO df (word, n) VALUES (?,?)", sorted(df.items()))
        for k, v in (("source", SOURCE), ("licence", LICENCE),
                     ("lang", L.code), ("gloss", G.code),
                     ("variety", L.variety or ""),
                     ("pairs", str(seen_pairs)), ("words", str(len(df))),
                     ("pivots", str(len(piv))), ("via", ",".join(vias)),
                     ("built", time.strftime("%Y-%m-%d")),
                     ("url", _url(files[0][0], files[0][1]))):
            c.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?,?)", (k, v))
        c.commit()
        c.close()
        os.replace(part, db)
        meter.end()
    except BaseException:
        try:
            c.close()
        except Exception:
            pass
        if os.path.isfile(part):
            os.unlink(part)
        raise

    if not keep:
        for p in got:
            try:
                os.unlink(p)
            except OSError:
                pass
        try:
            os.rmdir(tmp)
        except OSError:
            pass
    say("  %s-%s: %s pairs, %s words, %.1f MB"
        % (L.key, G.code, "{:,}".format(seen_pairs).replace(",", " "),
           "{:,}".format(len(df)).replace(",", " "),
           os.path.getsize(db) / 1e6))
    return seen_pairs


def status(say=print):
    say("Corpora, in %s/" % os.path.relpath(corpus.CORPUS_DIR, ROOT))
    say("")
    have = dict.fromkeys(corpus.installed())
    for L in languages.LANGS.values():
        # the language's own, then its varieties' (ar.egy)
        rows = [(a, b) for (a, b) in have if a == L.code or a.startswith(L.code + ".")]
        if rows:
            for a, b in rows:
                m = corpus.about(a, b)
                say("  %-3s -> %-3s  %8s pairs  %s  built %s"
                    % (a, b, m.get("pairs", "?"), m.get("source", ""),
                       m.get("built", "?")))
        else:
            say("  %-3s        --" % L.code)
    say("")
    say("  build one:  python3 lib/getcorpus.py <code> [gloss]")


def main():
    p = argparse.ArgumentParser(prog="getcorpus",
                                description=__doc__.splitlines()[0])
    p.add_argument("code", nargs="?", help="the language, or --all")
    p.add_argument("gloss", nargs="?", default="en",
                   help="the language its glosses are written in (default en)")
    p.add_argument("--all", action="store_true",
                   help="every language in the registry, glossed in `gloss`")
    p.add_argument("--keep", action="store_true",
                   help="keep the downloaded exports")
    a = p.parse_args()
    # the gloss is checked before anything is downloaded, and before --all
    # starts on eleven languages with a gloss that was never understood
    _known(a.gloss, "gloss language")
    if a.all:
        for L in languages.LANGS.values():
            if L.code == a.gloss:
                continue
            print("== %s" % L.name)
            try:
                build(L.code, a.gloss, keep=a.keep)
            except SystemExit as e:
                print("  %s" % e)
        return 0
    if not a.code:
        status()
        return 0
    _known(a.code, "language")
    build(a.code, a.gloss, keep=a.keep)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
