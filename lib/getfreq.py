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
import sqlite3
import sys
import threading
import time
import urllib.error

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import corpus                                                  # noqa: E402
import download                                                # noqa: E402
import languages                                               # noqa: E402

SOURCE = "Hermit Dave's FrequencyWords, from OpenSubtitles 2018 (opus.nlpl.eu)"
# WHAT OPUS ASKS of anyone who uses its OpenSubtitles corpus (its OpenSubtitles v2018 page, read 2026-12-15):
# "Please, add a link to http://www.opensubtitles.org/ to your website and to your reports and publications produced
# with the data!", and "Please cite the following article if you use any part of the corpus in your own work":
# the paper below.  The lists are word counts of that corpus; none of its sentences is used.
OPENSUBTITLES_LINK = "http://www.opensubtitles.org/"
OPENSUBTITLES_CITE = ("P. Lison and J. Tiedemann, 2016, OpenSubtitles2016: Extracting Large Parallel Corpora from "
                      "Movie and TV Subtitles. In Proceedings of the 10th International Conference on Language "
                      "Resources and Evaluation (LREC 2016)")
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


def declined_for(code):
    """corpus/<key>.freq.declined: written when the person removes the list, so that a thin pair's build does not
    fetch it again behind their back (fetch_for_pack); their own Get takes it away."""
    return os.path.join(corpus.CORPUS_DIR, "%s.freq.declined" % languages.get_or_default(code).key)


def declined(code):
    return os.path.isfile(declined_for(code))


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
            "built": meta.get("built", ""), "source": meta.get("source", ""), "licence": meta.get("licence", ""),
            "by": meta.get("by", "")}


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


def build(code, say=print, progress=None, cancel=None, *, by="", timeout=120):
    """Fetch `code`'s list, keep its words, write corpus/<key>.freq.txt and its note (.freq.json) -- the list
    appears whole or not at all, and the pack is then said to be behind it (lib/wordjobs.py).  `by` = "pack"
    when a thin pair's build fetched it (fetch_for_pack), written in the note so the page can say so."""
    if not has_list(code):
        raise SystemExit("there is no frequency list for %s" % languages.get_or_default(code).name)
    name, size, sha, _n, _kept = FILES[code]
    os.makedirs(corpus.CORPUS_DIR, exist_ok=True)
    dest = _download(code)
    say("  %s" % name)
    if not os.path.isfile(dest):
        try:
            download.fetch(BASE + name, dest, say=say, progress=progress, cancel=cancel, sha256=sha,
                           headers={"User-Agent": _agent()}, size=size, timeout=timeout)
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
    if by:
        note["by"] = by
    with io.open(meta_for(code) + ".part", "w", encoding="utf-8") as fh:
        json.dump(note, fh, ensure_ascii=False)
    os.replace(meta_for(code) + ".part", meta_for(code))
    for gone in (dest, declined_for(code)):                    # fetched again: no longer declined
        try:
            os.unlink(gone)
        except FileNotFoundError:
            pass
    meter.end()
    say("  %d words, %.1f MB" % (len(words), os.path.getsize(out) / 1e6))
    return out


def remove(code):
    """Take the list off disk (and any download of it left by a Stop).  -> whether there was one.

    Removing it is the person's word that they do not want it: a mark stays (declined_for), so a thin
    pair's next build ranks by its sentences instead of fetching the list again (fetch_for_pack)."""
    gone = False
    for p in (path_for(code), meta_for(code), _download(code)):
        if os.path.isfile(p):
            os.unlink(p)
            gone = True
    download.discard(_download(code))
    if has_list(code):
        os.makedirs(corpus.CORPUS_DIR, exist_ok=True)
        with io.open(declined_for(code), "w", encoding="utf-8") as fh:
            fh.write("removed %s\n" % time.strftime("%Y-%m-%d"))
    return gone


# ------------------------------------------------------------------ a thin pair gets its list by default
#
# WHY.  A pair with few sentences ranks its words by `df`, how many sentences hold each, and a few thousand
# sentences give most words a df of 1, 2 or 3: Persian-English (8,464 pairs) has 1,377 forms at df 2 where
# its third band ends and 4,826 at df 1.  Ranks inside such a tie are the order of the words' keys, so the
# band edges -- and with them the band rule, which keeps a sentence only for words of its own band -- fall
# by chance.  The list replaces those tied ranks by real ones, so a thin pair's build fetches it first,
# with its size said before (the pair's page, `pack_plan`), its bar and Stop (the build's task), and never
# as a failure: no network, a changed file or a refused request and the pack is built by its sentences, as
# before, with the reason said.
#
# WHAT "THIN" IS, measured on 3 December 2026 over every corpus Parseh builds (Tatoeba, the a0.8.0
# format): of the first THIN_RANKS ranks (the first three levels: a thin pair has rarely more), the share
# whose df is shared by TIE words or more -- a whole level's minimum (wordpack.BAND_MIN_WORDS) that the
# order of their keys alone places:
#
#     ca-en 0.87   fa-en 0.81   hi-en 0.77   ar-en 0.64   zh-en 0.44   es-en 0.04
#     de, fr, it, ja, tr -en and en-it 0.00
#
# The gap between 0.44 and 0.04 is wide, so THIN_SHARE = 0.25 is far from both.  The direct pairs alone
# would not do: zh-en (78,071 pairs, above PIVOT_BELOW) ties a sixth of its third band, ar-en (48,727, below
# it) more than half.  The share is worked out over the corpus's folded forms (`df`), not the pack's
# headwords: a cheap read the page can afford (one grouped query, kept until the corpus changes), and the
# headwords' counts are sums of those forms, tied the same way.
TIE = 50
THIN_RANKS = 3000
# Japanese's list is cut into other words than the sentences' (lib/wordpack.py FREQ_COVER: it holds 37% of the
# corpus's 500 commonest forms), so a build would read it and leave it unused: never fetched by default
CUT_APART = ("ja",)
THIN_SHARE = 0.25
_THIN = {}
_THIN_LOCK = threading.Lock()


def tied_share(code, gloss):
    """The share of the corpus's first THIN_RANKS ranks that a tie of TIE forms or more decides (0.0 - 1.0), or
    None when the pair has no corpus here."""
    path = corpus.path_for(code, gloss)
    try:
        st = os.stat(path)
    except OSError:
        return None
    stamp = (path, st.st_mtime_ns, st.st_size)
    with _THIN_LOCK:
        if stamp in _THIN:
            return _THIN[stamp]
    try:
        c = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
        try:
            groups = c.execute("SELECT n, COUNT(*) FROM df GROUP BY n ORDER BY n DESC").fetchall()
        finally:
            c.close()
    except sqlite3.Error:
        return None
    seen = tied = 0
    for _n, k in groups:
        take = min(k, THIN_RANKS - seen)
        if take <= 0:
            break
        seen += take
        if k >= TIE:
            tied += take
    share = round(tied / seen, 3) if seen else 0.0
    with _THIN_LOCK:
        _THIN[stamp] = share
    return share


def thin(code, gloss):
    share = tied_share(code, gloss)
    return share is not None and share >= THIN_SHARE


def pack_plan(code, gloss):
    """What building the pair's pack will fetch first -> {"freq": bool, "why", "plan", "tied"}: the list is
    fetched when the pair is thin, the language has one, it is not here, and the person has not removed it."""
    out = {"freq": False, "why": "", "plan": None, "tied": tied_share(code, gloss)}
    if not has_list(code):
        out["why"] = "no list"
    elif installed(code):
        out["why"] = "here"
    elif declined(code):
        out["why"] = "removed"
    elif languages.get_or_default(code).code in CUT_APART:
        out["why"] = "cut apart"
    elif not thin(code, gloss):
        out["why"] = "not thin"
    else:
        out.update(freq=True, why="thin", plan=plan(code))
    return out


def fetch_for_pack(code, gloss, say=print, progress=None, cancel=None, hold=None, timeout=30):
    """Before a pack's build ranks its words (lib/wordspage.py's build task, lib/wordjobs.py's build for
    another device): fetch the list when pack_plan says so.  -> "" when nothing was to be fetched, "fetched",
    or the reason it was not (the build goes on without it and says so).  A Stop (download.Cancelled) is the
    build's Stop and goes up.  `hold(left)`: the build's wait for Wi-Fi, for a build resumed after a restart
    (lib/metered.py: a download the person did not press for waits on mobile data).  `timeout` is short: an
    unreachable network answers nothing (offline is silence), and the pack must not wait two minutes for it."""
    pp = pack_plan(code, gloss)
    if not pp["freq"]:
        return ""
    size = (pp["plan"] or {}).get("download") or 0
    name = languages.get_or_default(code).name
    if hold:
        hold(size)
    # not "few": that word is the pair's page's own, for a pair under the three-sentence line (lib/wordspage.py
    # few_sentences); a thin pair is another thing (the a0.8.0 test review, lane R4's leftover)
    say("Getting the frequency list for %s (%s): its sentences cannot tell common words from rare ones"
        % (name, download.size_text(size)))
    try:
        build(code, say=lambda *_a: None, progress=progress, cancel=cancel, by="pack", timeout=timeout)
    except download.Cancelled:
        raise
    except SystemExit as e:
        # build's own words are for its Get button ("the next try carries on"); a pack's page says it shorter
        why = str(e)
        if why.startswith("could not download"):
            return "the frequency list could not be fetched (no network answered)"
        return why or "the frequency list could not be fetched"
    except Exception:                                          # noqa: BLE001 -- the pack is built without it
        return "the frequency list could not be fetched"
    return "fetched"


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in FILES:
        sys.exit("usage: python3 lib/getfreq.py <code>   fetch a language's frequency list (for developers;\n"
                 "       the pages fetch it: Settings > Reading help, or a pair's page of the Words door)")
    build(sys.argv[1])
