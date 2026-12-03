# SPDX-License-Identifier: GPL-3.0-or-later
"""A frequency list for a language, fetched from Settings > Reading help or
from a pair's page of the Words door (a0.8.0) -- lib/download.py's interface
(plan, build), so serve.py runs it as one more kind of reading download, with
its size said before, its bar, its Stop and its place on the activity list.

WHY A LIST AT ALL.  The Words door ranks a language's words by how many of
Tatoeba's sentences hold each (`df`), and Tatoeba over-counts its own
favourites: the name Tom is among the commonest "words" of every language it
has.  Where corpus/<key>.freq.txt is installed, lib/wordpack.py ranks by it
instead (one word a line, most common first: its reader folds each whole line,
so this file holds the words and nothing else).

THE SOURCE is Hermit Dave's FrequencyWords, counted from the OpenSubtitles
2018 corpus (OPUS): every word of a language's film and television subtitles,
with how often it is said -- the nearest free thing to how often a learner
will hear a word.  Its content is CC BY-SA 4.0 (the repository's code is
MIT); checked on its README on 3 December 2026.  The files are pinned to the
repository's last commit (it has not changed since 2022) and to the digest
each had that day, so what arrives is what was measured: a file that has
changed is refused, never installed as something else.

Every language Parseh teaches has one.  Japanese and Hindi have only the
whole list (`_full`, 34,504 and 21,309 words: their subtitles are fewer);
the others the 50,000 commonest words.  Chinese is the simplified list
(`zh_cn`).  Arabic's dialects have none of their own: their packs rank by
their sentences, as before.
"""
import io
import json
import os
import sys
import time
import urllib.error

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import corpus                                                  # noqa: E402
import download                                                # noqa: E402
import languages                                               # noqa: E402

SOURCE = "Hermit Dave's FrequencyWords, from OpenSubtitles 2018 (opus.nlpl.eu)"
LICENCE = "CC BY-SA 4.0"
HOME = "https://github.com/hermitdave/FrequencyWords"
COMMIT = "525f9b560de45753a5ea01069454e72e9aa541c6"
BASE = "https://raw.githubusercontent.com/hermitdave/FrequencyWords/%s/content/2018/" % COMMIT

# code -> (the file under BASE, its size in bytes, its sha256, the list's words, what the words-only file
# keeps in bytes): measured on 3 December 2026 from the pinned commit
FILES = {
    "ar": ("ar/ar_50k.txt", 805779, "bbe98b4b92902b392bdefa2e555a108fdb42a5dd79d261674be5ab666229e19f", 50000, 589656),
    "ca": ("ca/ca_50k.txt", 564792, "3140bdce43ae1cd40b2dfa2ec1291f4917f477ff7d0573e4b77c6f1bc1d3ffad", 50000, 448024),
    "de": ("de/de_50k.txt", 662497, "d9e50546fd7e8b6fe6542a2b33c51d1331092b2a3916ec09f80d97856068705b", 50000, 466245),
    "en": ("en/en_50k.txt", 622749, "5351ff405b1126ef555791dd4d9798a48e3e9a501a9fc481a9da957752cfb458", 50000, 400440),
    "es": ("es/es_50k.txt", 658626, "dcff3ad4316192f4dc4ff7d26e637c6ff314ef1ca0f3f720c5649018a71056c0", 50000, 437249),
    "fa": ("fa/fa_50k.txt", 764003, "96ea178f77022cdb2d358feb75a4fc474754daa224a4beba296ad777a514bdf7", 50000, 592002),
    "fr": ("fr/fr_50k.txt", 653452, "f81f7c570b6433764da99aa30f4dfb08d81c5926301377b709af23a13b1f9596", 50000, 438316),
    "hi": ("hi/hi_full.txt", 437828, "7ea1238ba983a3aae456c73d14e5f031ec59a1316d665af9b120d0c0fee61a8c", 21309, 390197),
    "it": ("it/it_50k.txt", 653205, "bb96cdcb56d28342c1e909db6b2525448b7767136b7e86a2ccc649a1be66fc19", 50000, 438666),
    "ja": ("ja/ja_full.txt", 402792, "581dd106a134ff9f2706e23cde9fe95cd24d96ead6357cd3bd3bba9e166a764e", 34504, 319526),
    "tr": ("tr/tr_50k.txt", 711935, "480192844e7fdfe9591bbf0b9cfbb96ed5751cfbba7024fd45d8cb7508e07d5c", 50000, 491915),
    "zh": ("zh_cn/zh_cn_50k.txt", 565895, "25599e00347b893e55c3058a748819b3fe19403291cd12f7c03af128e7f3fe45", 50000, 373067),
}


def _agent():
    try:
        import project
        import version
        return project.agent(version.VERSION)
    except Exception:                                          # noqa: BLE001 -- a courtesy header, never a fault
        return "Parseh"


def languages_with():
    """The languages Parseh teaches that have a list here."""
    return sorted(c for c in FILES if c in languages.LANGS)


def has_list(code):
    return code in FILES and code in languages.LANGS


def path_for(code):
    """corpus/<key>.freq.txt: the file lib/wordpack.py reads (asked each time: a test points CORPUS_DIR elsewhere)."""
    return os.path.join(corpus.CORPUS_DIR, "%s.freq.txt" % languages.get_or_default(code).key)


def meta_for(code):
    return os.path.join(corpus.CORPUS_DIR, "%s.freq.json" % languages.get_or_default(code).key)


def _download(code):
    """Where the source file is downloaded to before it is cut down to its words."""
    return os.path.join(corpus.CORPUS_DIR, "%s.freq.download" % languages.get_or_default(code).key)


def installed(code):
    return os.path.isfile(path_for(code))


def about(code):
    """{"have", "words", "size", "built", "source", "licence"} -- what the page says of the list here."""
    if not installed(code):
        return {"have": False, "available": has_list(code)}
    meta = {}
    try:
        with io.open(meta_for(code), encoding="utf-8") as fh:
            meta = json.load(fh)
    except (OSError, ValueError):
        pass
    try:
        size = os.path.getsize(path_for(code))
    except OSError:
        size = 0
    return {"have": True, "available": has_list(code), "size": size, "words": int(meta.get("words") or 0),
            "built": meta.get("built", ""), "source": meta.get("source", ""), "licence": meta.get("licence", "")}


def words_of(text):
    """The words of a FrequencyWords file in its order ("word count" a line, commonest first), the counts left
    out.  A line that is not a word and a whole number is skipped: the file is the source's, not ours."""
    out = []
    for line in text.splitlines():
        w, _, n = line.strip().rpartition(" ")
        w = w.strip()
        if w and n.isdigit():
            out.append(w)
    return out


def plan(code, *, probe=True):
    """What build(code) costs: the measured size of the pinned file, less any part of it already here, and the
    words-only file it becomes.  `probe` is taken for the shape of the call: the sizes are measured."""
    if code not in FILES:
        return download.plan(None)
    _f, size, _sha, _n, kept = FILES[code]
    dest = _download(code)
    have = size if os.path.isfile(dest) else download.leftover(dest)
    return download.plan(size, measured=True, kept=kept, have=have)


def build(code, say=print, progress=None, cancel=None):
    """Fetch `code`'s list, keep its words, write corpus/<key>.freq.txt and its note (.freq.json) -- the list
    appears whole or not at all, and the pack is then said to be behind it (lib/wordjobs.py)."""
    if not has_list(code):
        raise SystemExit("there is no frequency list for %s" % languages.get_or_default(code).name)
    name, size, sha, _n, _kept = FILES[code]
    os.makedirs(corpus.CORPUS_DIR, exist_ok=True)
    dest = _download(code)
    say("  %s" % name)
    if not os.path.isfile(dest):
        try:
            download.fetch(BASE + name, dest, say=say, progress=progress, cancel=cancel, sha256=sha,
                           headers={"User-Agent": _agent()}, size=size, timeout=120)
        except urllib.error.HTTPError as e:
            raise SystemExit("could not download the frequency list (%s)" % e)
        except download.Mismatch:
            raise SystemExit("the frequency list is not the file Parseh knows (it has changed at its source): "
                             "nothing was installed")
        except (download.Cancelled, SystemExit):
            raise
        except OSError as e:
            raise SystemExit("could not download the frequency list (%s). What came is kept: the next try "
                             "carries on from there." % e)
    meter = download.Meter(progress, cancel, total=size)
    with io.open(dest, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    meter.at(size // 2)
    words = words_of(text)
    if not words:
        raise SystemExit("the frequency list holds no words")
    out = path_for(code)
    part = out + ".part"
    with io.open(part, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(words) + "\n")
    meter.at(size)
    os.replace(part, out)                    # atomic: a pack being built never reads half a list
    note = {"source": SOURCE, "licence": LICENCE, "home": HOME, "file": name, "commit": COMMIT,
            "built": time.strftime("%Y-%m-%d"), "words": len(words)}
    with io.open(meta_for(code) + ".part", "w", encoding="utf-8") as fh:
        json.dump(note, fh, ensure_ascii=False)
    os.replace(meta_for(code) + ".part", meta_for(code))
    try:
        os.unlink(dest)
    except FileNotFoundError:
        pass
    meter.end()
    say("  %d words, %.1f MB" % (len(words), os.path.getsize(out) / 1e6))
    return out


def remove(code):
    """Take the list off disk (and any download of it left by a Stop).  -> whether there was one."""
    gone = False
    for p in (path_for(code), meta_for(code), _download(code)):
        if os.path.isfile(p):
            os.unlink(p)
            gone = True
    download.discard(_download(code))
    return gone


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in FILES:
        sys.exit("usage: python3 lib/getfreq.py <code>   fetch a language's frequency list (for developers;\n"
                 "       the pages fetch it: Settings > Reading help, or a pair's page of the Words door)")
    build(sys.argv[1])
