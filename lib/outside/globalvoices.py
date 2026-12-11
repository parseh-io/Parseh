#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Global Voices: every language its files pair with English.

WHAT IT IS (6.5).  News stories of the Global Voices site, translated by its
volunteers ("Lingua volunteers have translated Global Voices stories into
many dozens of languages").  Licence: CC BY 3.0; its attribution policy
(updated 9 April 2025): "you must include a link to the original Global
Voices story and the name of the author".

WHERE.  OPUS's copy, release v2018q4, no login, at
`https://object.pouta.csc.fi/OPUS-GlobalVoices/v2018q4/xml/`: `<a>-<b>.xml.gz`
says which sentence answers which, `<lang>.zip` holds the stories (one XML
file each, its words one by one).  OPUS's README asks that Tiedemann 2012
("Parallel Data, Tools and Interfaces in OPUS", LREC 2012) be cited; its
LICENSE says the data keeps the licence of its source.  Each file is pinned
by its size and the ETag the store gave on 2026-12-04, and the small ones by
their SHA-256.  THE ENGLISH STORIES ARE ONE ZIP OF 366 MB: it is never
fetched whole.  Its central directory is read from its end, and then only
the stories the pair's links name, each checked by the CRC-32 the directory
gives it (httpparts.Remote; zipfile checks it).

WHAT IS TAKEN.
  * Only a sentence inside a paragraph (`P`) and outside a `QUOTE`: a quote
    is a tweet or a blog, another person's text, which Global Voices'
    licence does not cover.  No title, no headline, no caption.
  * Only a link of one sentence to one sentence.
  * A story with no author named is left out (both sides).
  * A machine cut the stories into sentences and linked them; how could not
    be read.  So a pair is used only when the pack's own aligner
    (lib/wordalign.py) finds that the two sides say the same thing:
    `same_meaning()`, fitted on 100 pairs read by hand (MEANING_FLOOR).
  * A pair whose two sides both name a translator is two translations of a
    third text: it enters as a pivoted pair (source 4; decided).

CREDIT per sentence: the story's title, author and translator, the links to
both stories, Global Voices, CC BY 3.0; OPUS and its paper on the licences
page.
"""
import gzip
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.realpath(__file__))
if os.path.dirname(HERE) not in sys.path:
    sys.path.insert(0, os.path.dirname(HERE))
import outside                                     # noqa: E402
from outside import httpparts                      # noqa: E402

NAME = "Global Voices"
LICENCE = "CC BY 3.0"
RELEASE = "v2018q4"
BASE = "https://object.pouta.csc.fi/OPUS-GlobalVoices/%s/xml/" % RELEASE
OPUS_CITE = ("J. Tiedemann, 2012, Parallel Data, Tools and Interfaces in OPUS. In Proceedings "
             "of the 8th International Conference on Language Resources and Evaluation (LREC 2012)")

# OPUS's names where they are not Parseh's
OPUS_CODE = {"ja": "jp", "zh": "zhs"}

# file -> (size, ETag, SHA-256 or None for one read in parts), read 2026-12-04
FILES = {
    "en.zip": (365757955, "5c0c349d1ce1862d7ee3e4f8ce06cdee", None),
    "en-fa.xml.gz": (58025, "d0beba8ba8d341699fbaa2bf6276c042",
                     "b0d2a5c82c90155fd5786402ac39ef8bcf1fe42fe5ec923c165e065ea629de07"),
    "fa.zip": (2084978, "d149aad8e2cd5f2c214d357275ebab2a",
               "4da1ade3bfd20293966e9d1284c8a293d94b05d2e8d3c428723b89785d4f1caa"),
    "ca-en.xml.gz": (110241, "8e2f1e296eb97682d90c576ef1015c4e",
                     "1ced4f65ebcf604bc56c2f93ec2c39c5cd6df8608c2fe4117b0ace44b62c5bd2"),
    "ca.zip": (4503827, "f46962edfe4329a47b3e6960d852c2a0",
               "b4cc9cd4c09b409ba178e6a43a2cec7f1b4ba3b0a15380a59dbf43a2e318790c"),
}
# filled in from globalvoices_files.json beside this module: the other languages
import json as _json                               # noqa: E402
_more = os.path.join(HERE, "globalvoices_files.json")
if os.path.isfile(_more):
    with open(_more, encoding="utf-8") as _f:
        for _k, _v in _json.load(_f).items():
            FILES.setdefault(_k, tuple(_v))

# The same-meaning test (fitted on 100 pairs read by hand, 2026-12-04; see
# docs/words.md "Global Voices: the same-meaning test").
MEANING_FLOOR = 0.20


def opus(code):
    return OPUS_CODE.get(code, code)


def link_file(code, gloss):
    a, b = sorted((opus(code), opus(gloss)))
    return "%s-%s.xml.gz" % (a, b)


def offered(code, gloss):
    """Only with English, a language (no variety), and a link file OPUS has."""
    if "en" not in (code, gloss) or code == gloss or "." in code or "." in gloss:
        return False
    return link_file(code, gloss) in FILES


# ------------------------------------------------------------ the links
def links(data):
    """[(from doc, to doc, [(from ids, to ids)])] out of a link file's XML."""
    out = []
    root = ET.fromstring(data)
    for grp in root.iter("linkGrp"):
        pairs = []
        for ln in grp.iter("link"):
            x = ln.get("xtargets") or ""
            a, _s, b = x.partition(";")
            pairs.append((a.split(), b.split()))
        out.append((grp.get("fromDoc"), grp.get("toDoc"), pairs))
    return out


# ------------------------------------------------------------ one story
def story(data):
    """{url, title, author, translator, s: {id: (text, where)}} of one
    story's XML; `where` is 'P' for a sentence of a paragraph outside a
    quote, else the element that holds it (QUOTE, TITLE, HEADLINE, ...)."""
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return None
    # the English files cut even the address into words
    info = {"url": re.sub(r"\s+", "", root.findtext("URL") or ""), "title": "", "author": "",
            "translator": "", "s": {}}
    # a file that keeps the spaces after its words (Persian's) is joined by
    # them; one that does not (English's: every word on a line of its own) is
    # joined the way English is written
    spaced = any((w.tail or "").startswith(" ") for w in root.iter("w"))
    a = root.find(".//AUTHOR")
    t = root.find(".//TRANSLATOR")
    info["author"] = (a.get("name") or "").strip() if a is not None else ""
    info["translator"] = (t.get("name") or "").strip() if t is not None else ""

    def walk(el, where):
        for ch in el:
            tag = ch.tag
            if tag == "s":
                info["s"][ch.get("id")] = (_text(ch, spaced), where)
                continue
            if tag == "QUOTE":
                walk(ch, "QUOTE")
            elif tag == "P":
                walk(ch, where if where == "QUOTE" else "P")
            else:
                walk(ch, tag if where in ("P", "document") else where)
    walk(root, "document")
    ttl = root.find("TITLE")
    if ttl is not None:
        info["title"] = " ".join(_text(s, spaced) for s in ttl.iter("s"))
    return info


_AGAINST_BEFORE = set(".,;:!?%)]}\u2019\u201d\u2026")
_AGAINST_AFTER = set("([{$\u2018\u201c")
_CLITIC = re.compile(r"^(n't|['\u2019](s|re|ve|ll|d|m|t))$", re.I)


def detokenize(words):
    """English words one by one, joined the way English is written: no space
    before a full stop, a closing bracket or `n't`, none after an opening
    bracket, and a straight quote against the words it opens or closes."""
    out, glue, quote_open = "", True, False
    for w in words:
        if not w:
            continue
        if w == '"':
            if quote_open:
                out += w
                glue = False
            else:
                out += ("" if glue else " ") + w
                glue = True
            quote_open = not quote_open
            continue
        if glue or w in _AGAINST_BEFORE or _CLITIC.match(w):
            out += w
        else:
            out += " " + w
        glue = w in _AGAINST_AFTER
    return out


# THE SPLIT APOSTROPHE (fixes.md 20): OPUS cut English's contractions at the apostrophe and the words were joined
# with a space after it ("haven’ t", "Syria’ s"), which made "haven" a word to learn.  Only English's own endings
# after a letter: a closing quotation mark followed by a word ("‘mondo’ sto") is left alone.
_SPLIT_APOSTROPHE = re.compile(r"(?<=[A-Za-z])([\u2019'])\s+(s|t|d|ll|re|ve|m)\b", re.I)
# A SENTENCE THAT ENDS IN A COLON OR A COMMA (fixes.md 20): the lead-in of a quotation the import left out, or a
# sentence cut at a comma (Chinese's ， and 、, Arabic's ،).  Ranked last by the pack (wordpack RULE_GV_CUT).
_CUT_ENDS = (":", ",", "\uff1a", "\uff0c", "\u3001", "\u060c")


def mend_credit(line):
    """A credit line kept by a corpus fetched before a0.8.3 (fixes.md 11 (b)), which named the other side's
    translator on an original: "“T”, by A, translated by Y — “T2”, by B, translated by Y; ..." -> the first half
    without it.  A pair of one translation (not pivoted) has a translator on one side only, so a name on both is
    the old mistake."""
    head, sep, rest = (line or "").partition(" — ")
    if not sep:
        return line
    mine = re.search(r", translated by ([^,;—]+)$", head)
    other = re.search(r", translated by ([^,;—]+?)(?:;|$)", rest)
    if mine and other and mine.group(1).strip() == other.group(1).strip():
        return head[:mine.start()] + sep + rest
    return line


def close_apostrophe(text):
    """English's split contraction closed: "haven’ t" -> "haven’t"; anything else as it is."""
    return _SPLIT_APOSTROPHE.sub(r"\1\2", text or "") if text else text


def cut_off(text):
    """Whether a sentence ends in a colon or a comma (a closing quotation mark or bracket after it counted too)."""
    t = (text or "").rstrip().rstrip("\"'\u201d\u2019\u00bb)]").rstrip()
    return t.endswith(_CUT_ENDS)


def _text(s, spaced=True):
    """A sentence's words joined as they were written: a word whose closing
    tag is followed by a space had a space after it.  In a file that kept no
    such space, the words are joined with spaces and the marks that are
    written against a word put back against it."""
    words = [w.text or "" for w in s.iter("w")]
    if not spaced:
        return close_apostrophe(outside.clean(detokenize(words)))
    out = []
    for w in s.iter("w"):
        out.append(w.text or "")
        out.append(" " if (w.tail or "").startswith(" ") else "")
    return close_apostrophe(outside.clean("".join(out)))


# ------------------------------------------------------------ meaning
def words(code, text):
    import languages
    L = languages.get(code)
    if L.spaced:
        return [w.lower() for w in L.split_words(text) if any(c.isalnum() for c in w)]
    return [c for c in text if c.isalnum()]


def train(pairs, code, gloss, extra=()):
    """A word alignment model (lib/wordalign.py) over the candidate pairs and
    `extra` [(src, dst)] (the pair's Tatoeba sentences, where there are)."""
    import wordalign
    m = wordalign.Model()
    for s, d in list(extra) + list(pairs):
        m.add(words(code, s), words(gloss, d))
    m.fit()
    return m


def meaning_score(model, code, gloss, src, dst):
    """The share of the two sides' words that both directions of the model
    link to each other (the strict intersection, before any growing):
    2 * links / (words on one side + words on the other)."""
    fs = [model.vf.get(w) for w in words(code, src)]
    ts = [model.vt.get(w) for w in words(gloss, dst)]
    if not fs or not ts:
        return 0.0
    nf, nt, fwd, bwd = model.nf, model.nt, model.fwd, model.bwd
    best_f = {}
    for j, e in enumerate(ts):
        if e is None:
            continue
        bi, bp = None, fwd.get(nf * nt + e, 0.0)
        for i, s in enumerate(fs):
            if s is not None:
                p = fwd.get(s * nt + e, 0.0)
                if p > bp:
                    bi, bp = i, p
        if bi is not None:
            best_f[j] = bi
    best_b = {}
    for i, s in enumerate(fs):
        if s is None:
            continue
        bj, bp = None, bwd.get(nt * nf + s, 0.0)
        for j, e in enumerate(ts):
            if e is not None:
                p = bwd.get(e * nf + s, 0.0)
                if p > bp:
                    bj, bp = j, p
        if bj is not None:
            best_b[i] = bj
    inter = sum(1 for j, i in best_f.items() if best_b.get(i) == j)
    return 2.0 * inter / (len(fs) + len(ts))


# ------------------------------------------------------------ the reader
def candidates(code, gloss, link_data, docs_of, counts=None):
    """The one-to-one links outside quotes with an author named on both sides:
    [(src, dst, ref, credit, pivoted)].  `docs_of(lang, [doc])` gives {doc:
    story(...)}; the link file's own direction is followed whichever side
    is the language learned."""
    counts = counts if counts is not None else outside.Counts()
    groups = links(link_data)
    a_lang = groups[0][0].split("/")[0] if groups else None
    swap = a_lang != opus(code)
    need_a = sorted({g[0] for g in groups})
    need_b = sorted({g[1] for g in groups})
    docs_a = docs_of(groups[0][0].split("/")[0] if groups else "", need_a)
    docs_b = docs_of(groups[0][1].split("/")[0] if groups else "", need_b)
    out = []
    for fa, fb, pairs in groups:
        sa, sb = docs_a.get(fa), docs_b.get(fb)
        if sa is None or sb is None:
            counts.leave("a story missing from the files", len(pairs))
            continue
        if not sa["author"] or not sb["author"]:
            counts.leave("a story with no author named", len(pairs))
            continue
        for xa, xb in pairs:
            counts.note("links read")
            if len(xa) != 1 or len(xb) != 1:
                counts.leave("not one sentence to one sentence")
                continue
            ta, wa = sa["s"].get(xa[0], ("", None))
            tb, wb = sb["s"].get(xb[0], ("", None))
            if wa == "QUOTE" or wb == "QUOTE":
                counts.leave("inside a quote")
                continue
            if wa != "P" or wb != "P":
                counts.leave("a title, headline or caption")
                continue
            if not ta or not tb:
                counts.leave("empty")
                continue
            src, dst = (tb, ta) if swap else (ta, tb)
            s_src, s_dst = (sb, sa) if swap else (sa, sb)
            if not outside.in_script(code, src) or not outside.in_script(gloss, dst):
                counts.leave("not in the language's script")
                continue
            pivoted = bool(s_src["translator"] and s_dst["translator"])
            cred = {"collection": NAME, "licence": LICENCE,
                    "title": s_src["title"], "author": s_src["author"],
                    # the translator of THIS side only (fixes.md 11 credits (b)): an original names none, and
                    # the other side's translator is named with the other side
                    "translator": s_src["translator"],
                    "title_other": s_dst["title"], "author_other": s_dst["author"],
                    "translator_other": s_dst["translator"],
                    "link": s_src["url"], "link_other": s_dst["url"]}
            ref = "globalvoices:%s:%s" % ((fb if swap else fa).rsplit("/", 1)[-1].split(".")[0],
                                          (xb if swap else xa)[0])
            out.append((src, dst, ref, cred, pivoted))
    return out


# THE ALIGNER IS TRAINED ON A BOUNDED SAMPLE: every candidate and every Tatoeba
# pair of a pair measured when the floor was fitted (Arabic, the largest: 13,708
# candidates, 50,849 Tatoeba pairs), an even sample of a larger one.  Trained on
# all of Spanish's 250,000 candidates and 284,000 Tatoeba pairs it held 5.4 GB.
TRAIN_MAX = 30_000
EXTRA_MAX = 60_000


def evenly(items, most):
    """`items` (a list), or `most` of them taken at even steps."""
    items = list(items)
    if len(items) <= most:
        return items
    step = len(items) / float(most)
    return [items[int(k * step)] for k in range(most)]


def pairs(code, gloss, link_data, docs_of, counts=None, extra=(), fits=None, floor=MEANING_FLOOR):
    """Yield outside.Pair, every check of 6.5 done.  `fits(code, src, gloss,
    dst)` is the corpus's length range: a pair outside it is counted and
    dropped before the aligner is trained (the aligner is trained on what
    stays, and on `extra`)."""
    counts = counts if counts is not None else outside.Counts()
    cands = candidates(code, gloss, link_data, docs_of, counts)
    if fits is not None:
        kept = []
        for c in cands:
            if fits(code, c[0], gloss, c[1]):
                kept.append(c)
            else:
                counts.leave("outside the length range")
        cands = kept
    if not cands:
        return
    model = train(evenly([(c[0], c[1]) for c in cands], TRAIN_MAX), code, gloss,
                  evenly(sorted(extra), EXTRA_MAX))
    seen = set()
    for src, dst, ref, cred, pivoted in cands:
        if meaning_score(model, code, gloss, src, dst) < floor:
            counts.leave("the two sides do not say the same thing")
            continue
        if (src, dst) in seen:
            counts.leave("the same pair again")
            continue
        seen.add((src, dst))
        counts.take()
        if pivoted:
            counts.note("pivoted: a translator named on both sides")
        yield outside.Pair(src, dst, ref, cred, outside.PIVOTED if pivoted else outside.GLOBAL_VOICES)


# ------------------------------------------------------------ the network
def _zip_docs(zf, lang, names, counts=None):
    """{doc name in the link file: story} for the members of `zf` named."""
    out = {}
    want = {}
    for n in names:
        member = "GlobalVoices/xml/" + n[:-3] if n.endswith(".gz") else "GlobalVoices/xml/" + n
        want[member] = n
    infos = [zf.getinfo(m) for m in want if m in zf.NameToInfo]
    if isinstance(zf.fp, httpparts.Remote):
        zf.fp.prefetch([(i.header_offset, i.compress_size + 30 + len(i.filename) + 256)
                        for i in infos], gap=64 << 10)
    for i in infos:
        got = story(zf.read(i))
        if got is not None:
            out[want[i.filename]] = got
    return out


def open_zip(name, workdir, stack, say=None, cancel=None):
    """A story zip: fetched whole and checked by its SHA-256 where it is
    small, read in parts (its central directory, then the stories wanted,
    each checked by its CRC-32) where it is not.  -> (ZipFile, Remote or
    None)."""
    size, etag, sha = FILES[name]
    if sha:
        p = stack.enter_context(outside.fetched(BASE + name, workdir, "gv-" + name, sha256=sha,
                                                say=say, cancel=cancel, size=size))
        return zipfile.ZipFile(p), None
    remote = httpparts.Remote(BASE + name, size=size, etag=etag)
    return zipfile.ZipFile(remote), remote


def fetch_pairs(code, gloss, workdir, counts=None, say=None, cancel=None, extra=(), fits=None,
                meter=None):
    """The network side: the link file, the language's stories and only the
    English stories the links name."""
    import contextlib
    if not offered(code, gloss):
        return
    lf = link_file(code, gloss)
    size, _etag, sha = FILES[lf]
    with outside.fetched(BASE + lf, workdir, "gv-" + lf, sha256=sha, say=say, cancel=cancel,
                         size=size) as p:
        with open(p, "rb") as f:
            data = gzip.decompress(f.read())
    with contextlib.ExitStack() as stack:
        zips = {}
        for lang in sorted({opus(code), opus(gloss)}):
            zips[lang] = open_zip("%s.zip" % lang, workdir, stack, say, cancel)

        def docs_of(lang, names):
            return _zip_docs(zips[lang][0], lang, names)

        yield from pairs(code, gloss, data, docs_of, counts, extra, fits)
        if meter is not None:
            for lang, (_z, remote) in zips.items():
                if remote is not None:
                    meter["%s.zip" % lang] = {"bytes": remote.bytes, "calls": remote.calls}
