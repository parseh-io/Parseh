#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The Persian and Catalan treebanks: sentences with each word's lemma.

WHERE (6.7).  Universal Dependencies 2.19 (15 November 2026), each treebank a
public repository `github.com/UniversalDependencies/<name>` whose tag `r2.19`
is the commit written below; its three CoNLL-U files (train, dev, test) are
fetched one by one from raw.githubusercontent.com, each with its SHA-256.
The sentence is the `# text =` line.

    treebank            licence        sentences  asks to be cited
    UD_Persian-PerDT    CC BY-SA 4.0   29,107     Rasooli, Safari, Moloodi, Nourian 2020
    UD_Persian-Seraji   CC BY-SA 4.0    5,997     Seraji, Ginter, Nivre 2016
    UD_Catalan-AnCora   CC BY 4.0      16,678     Taulé, Martí, Recasens 2008

ANCORA'S LICENCE.  Its README still has an old paragraph on a GNU licence; its
changelog says "The license changed to CC BY 4.0
(https://doi.org/10.5281/zenodo.4762030)", its LICENSE.txt and its metadata
say CC BY 4.0, and so does that record.  CC BY 4.0 it is.

EACH FORM'S WORD IS GIVEN.  Lemma and part of speech were checked by hand, so
a sentence carries them (`Solo.words`: [(form, lemma, upos)]), for the sense
rule of the pack (whose form it is) in place of an analyzer.  A token the
treebank splits into words (Catalan `del` = `de` + `el`) is one entry, its
lemmas and parts joined by `+`.

Most sentences are long (17 to 33 words on average): the length range of the
corpus leaves most of them out, and the report says how many pass.

NOT TAKEN: Hindi's and Arabic's treebanks (HDTB and PADT are non-commercial;
NYUAD comes without its text); the other Persian ones (licence not read for
this); the other languages' (licences not read).
"""
import os
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
if os.path.dirname(HERE) not in sys.path:
    sys.path.insert(0, os.path.dirname(HERE))
import outside                                     # noqa: E402

RELEASE = "UD 2.19"
ORG = "UniversalDependencies"

# name -> (language, licence, the paper it asks to be cited, commit of r2.19,
#          {file: (size, SHA-256)}), read 2026-12-04
TREEBANKS = {
    "UD_Persian-PerDT": (
        "fa", "CC BY-SA 4.0",
        "Mohammad Sadegh Rasooli, Pegah Safari, Amirsaeid Moloodi, Alireza Nourian. "
        "The Persian Dependency Treebank Made Universal. 2020",
        "8b1b05819c6b5972f5f5a02e673e396707de2e35",
        {"fa_perdt-ud-train.conllu": (48130659, "5399c9543e31a9fbe9d994292b7b73b51a6e304e73e308eadc3a5b02c8f29a6d"),
         "fa_perdt-ud-dev.conllu": (2656427, "6dd8614902dbe1e02e5fc3caae912982f3675378b14b5a1a71e6b2784917917b"),
         "fa_perdt-ud-test.conllu": (2572256, "4daf1fbf1bf9e0e36ac15c8ce1fe050740c7dc016cd0fdeb67b785699c1d599d")}),
    "UD_Persian-Seraji": (
        "fa", "CC BY-SA 4.0",
        "Mojgan Seraji, Filip Ginter, Joakim Nivre. Universal Dependencies for Persian. "
        "LREC 2016",
        "7dfc5e06a954f2d9489879698e85574dffc2d530",
        {"fa_seraji-ud-train.conllu": (12456122, "2b16673c1b2ecd87156dacfef336f0988a7f7c74088ccb47ca916553f77d3646"),
         "fa_seraji-ud-dev.conllu": (1629324, "6ec75ba085fd8524c62b7b3192b6d5f07b5466ed62817a5215fa60770ca637ee"),
         "fa_seraji-ud-test.conllu": (1653676, "93379b9665b518ed6a384eb792d24e42ad832ff06eb15f8acdf22830d6b05417")}),
    "UD_Catalan-AnCora": (
        "ca", "CC BY 4.0",
        "Mariona Taulé, M. Antònia Martí, Marta Recasens. AnCora: Multilevel Annotated "
        "Corpora for Catalan and Spanish. LREC 2008",
        "4d601847bbe61c2f0517886b3a01f922a94313cd",
        {"ca_ancora-ud-train.conllu": (39851190, "35d804f56173c1a4609282d5f9ebc278203c43480aa624fd71fe50b69dec3255"),
         "ca_ancora-ud-dev.conllu": (5441921, "ecc3a7b501a93020957d74d1fcf57b0bfa972d0ec7f6d423f13d7bc3a640a2f4"),
         "ca_ancora-ud-test.conllu": (5534295, "5f8d0ad5053cc855c658710cefc003d583f63e40f9c712a48c90f8be1d57dc2c")}),
}
ANCORA_CHANGELOG = ("The license changed to CC BY 4.0 (https://doi.org/10.5281/zenodo.4762030).")


def for_language(code):
    """The treebanks of a language, in order (none for a variety)."""
    return [n for n, t in TREEBANKS.items() if t[0] == code]


def file_url(name, fname):
    return "https://raw.githubusercontent.com/%s/%s/%s/%s" % (ORG, name, TREEBANKS[name][3], fname)


def credit(name):
    _code, licence, paper, commit, _f = TREEBANKS[name]
    return {"collection": name, "licence": licence, "paper": paper, "release": RELEASE,
            "link": "https://github.com/%s/%s/tree/%s" % (ORG, name, commit)}


def sentences(text):
    """[(sent_id, text, [(form, lemma, upos)])] out of a CoNLL-U file."""
    out, sid, txt, words = [], None, None, []
    for line in text.splitlines():
        if not line.strip():
            if txt is not None:
                out.append((sid, txt, words))
            sid, txt, words = None, None, []
            continue
        if line.startswith("#"):
            k, _sep, v = line[1:].partition("=")
            k = k.strip()
            if k == "sent_id":
                sid = v.strip()
            elif k == "text":
                txt = v.strip()
            continue
        cols = line.split("\t")
        if len(cols) < 4:
            continue
        tid = cols[0]
        if "." in tid:                       # an empty node
            continue
        if "-" in tid:                       # a token made of several words
            b = int(tid.split("-")[1])
            words.append([cols[1], [], [], b])
            continue
        n = int(tid)
        if words and isinstance(words[-1], list) and n <= words[-1][3]:
            words[-1][1].append(cols[2])
            words[-1][2].append(cols[3])
            if n == words[-1][3]:
                f, ls, us, _b = words[-1]
                words[-1] = (f, "+".join(ls), "+".join(us))
            continue
        words.append((cols[1], cols[2], cols[3]))
    if txt is not None:
        out.append((sid, txt, words))
    return out


def solos_from(name, fname, text, counts=None):
    """Yield outside.Solo out of one CoNLL-U file of treebank `name`."""
    counts = counts if counts is not None else outside.Counts()
    code = TREEBANKS[name][0]
    cred = credit(name)
    for sid, txt, words in sentences(text):
        counts.note("sentences read")
        s = outside.clean(txt)
        if not s or not outside.in_script(code, s):
            counts.leave("not in the language's script")
            continue
        counts.take()
        yield outside.Solo(s, "ud:%s:%s:%s" % (name, fname.rsplit("-", 1)[-1].split(".")[0], sid),
                           cred, [tuple(w) for w in words])


def fetch_solos(code, workdir, counts=None, say=None, cancel=None, names=None):
    """The sentences of the language's treebanks (`names`: only these)."""
    for name in for_language(code):
        if names is not None and name not in names:
            continue
        for fname, (size, sha) in TREEBANKS[name][4].items():
            with outside.fetched(file_url(name, fname), workdir, fname, sha256=sha, say=say,
                                 cancel=cancel, size=size) as p:
                with open(p, encoding="utf-8") as f:
                    text = f.read()
            yield from solos_from(name, fname, text, counts)
