#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Fetch the synonym table the meaning-based aligner uses: `mt/synonyms.en.json`
(and, from the same download, WordNet's coarse classes: `mt/lexnames.en.json`).

    python3 lib/getsyn.py              get it (or say it is already there)
    python3 lib/getsyn.py --rebuild    fetch WordNet again and build fresh
    python3 lib/getsyn.py --remove     take it off disk

WHAT IT IS FOR.  `lib/mt.js`'s aligner marks the words of a machine's reading
that are a chunk's, by what the dictionary says the chunk's words mean in
English.  Where the model chose a different English word for the same idea --
`begin` where the dictionary says `start`, `help` where it says `aid` -- an
exact-word match finds nothing.  This file is that other word's list: for a
stem the aligner already computes, the OTHER stems that are the same word in
one of its senses.  A synonym match is real evidence and is used, but it is
weaker evidence than the word itself, so `lib/mt.js` scores it below an exact
or an inflected match (`SYN_Q` there) -- never above it.

WHERE IT COMES FROM.  Princeton WordNet 3.1, whose synsets already ARE what
this needs: a set of words a lexicographer judged interchangeable in one
sense.  It is not a translation resource and it is not paraphrase data mined
from a model -- it is the same kind of dictionary judgement `dict/<code>.db`
already carries, in English, without senses or a language attached.  Public
domain-adjacent: WordNet's own licence (in every one of its data files)
allows redistribution and modification without royalty, on condition its
copyright notice travels with it, which the built file's `licence` key does.

ONE SENSE, NOT EVERY SENSE.  A synset is worth using only where BOTH of its
words treat it as their OWN FIRST-LISTED sense (WordNet's own index files
order a word's senses, most frequent first) -- not where either word merely
appears in it. Skipping that test was measured to pollute `mountain` (a land
mass) with `heap`, `batch`, `lot` and a dozen other words for the *quantity*
idiom "a mountain of paperwork", because `heap`'s own first sense IS that
idiom -- even though it is nowhere near `mountain`'s.  Requiring the synset to
be the first sense of BOTH words drops that whole cluster and keeps
`begin`<->`start`, `help`<->`aid`, `small`<->`little`: 101,880 candidate pairs
falls to 64,206 once each side has to agree, and the biggest group shrinks
from 74 words to 26.

WORDNET'S CLASSES, FOR THE WORDS DOOR (a0.8.0).  Every synset is filed by
WordNet's lexicographers in one of some forty-five classes (`noun.food`,
`verb.motion`, `adj.all`) -- its lex_filenum, named by the archive's
`lexnames` file.  `mt/lexnames.en.json` keeps, for each lemma (lower case,
spaces for WordNet's underscores, multiword ones included), the class of its
FIRST sense in each part of speech, for the reason the synonyms use only the
first: `dog` is noun.animal, and verb.motion (to chase), and not the
noun.person of "you lucky dog".  The Words door offers the classes as topics, in English directly and
for another language through a word's first English gloss.  Built from the
same archive in the same get(): a table without the other is fetched again.

NOTHING IS COMMITTED.  It is built into `mt/`, which is gitignored for the
reason `dict/` is: somebody else's work, downloaded once.  A machine with
none of it gets marks by the dictionary's own words alone, exactly as before
this file existed -- `lib/mt.js` asks for it once and is not offered a switch
that cannot work if the fetch 404s.
"""
import argparse
import collections
import gzip
import io
import json
import os
import re
import sys
import tarfile
import time
import urllib.error

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import version                                                # noqa: E402  who is asking: UA
import project        # noqa: E402  where Parseh lives, for the line a download introduces itself with: UA
import download       # noqa: E402  resumable, stoppable, and says how far

MT_DIR = os.path.join(ROOT, "mt")
OUT = os.path.join(MT_DIR, "synonyms.en.json")
# THE SHAPE OF OUT, as a number (lib/version.py FORMATS); the file carries
# none.  RAISE IT when the shape changes so that the Parseh before this one
# would read the table wrong.
FORMAT = 1

WORDNET_URL = "https://wordnetcode.princeton.edu/wn3.1.dict.tar.gz"
SOURCE = "WordNet 3.1 (Princeton University)"
LICENCE = "WordNet 3.0 licence (free redistribution and modification)"
UA = project.agent(version.VERSION)

# WHAT IT COSTS, MEASURED: WordNet 3.1's archive (16 358 468 bytes, as its
# server gave them on 2026-09-25 -- the file has not changed since February
# 2012) and the table built from it on 2026-09-24.  Read by plan().
MEASURED = (16_358_468, 1_004_000)
# mt/lexnames.en.json as built from that archive on 2026-12-03: 147 478
# lemmas, 4 599 290 bytes
LEX_MEASURED = 4_600_000

# WordNet's lexicographer files, by number: the archive's own `dict/lexnames`
# is read first; this is that file's list (unchanged since WordNet 2.0), for
# an archive that should lack it.
LEXNAMES = (
    "adj.all", "adj.pert", "adv.all", "noun.Tops", "noun.act", "noun.animal",
    "noun.artifact", "noun.attribute", "noun.body", "noun.cognition",
    "noun.communication", "noun.event", "noun.feeling", "noun.food", "noun.group",
    "noun.location", "noun.motive", "noun.object", "noun.person",
    "noun.phenomenon", "noun.plant", "noun.possession", "noun.process",
    "noun.quantity", "noun.relation", "noun.shape", "noun.state",
    "noun.substance", "noun.time", "verb.body", "verb.change", "verb.cognition",
    "verb.communication", "verb.competition", "verb.consumption", "verb.contact",
    "verb.creation", "verb.emotion", "verb.motion", "verb.perception",
    "verb.possession", "verb.social", "verb.stative", "verb.weather", "adj.ppl")


def lex_out():
    """mt/lexnames.en.json, beside the synonym table (asked each time: a test
    points OUT elsewhere)."""
    return os.path.join(os.path.dirname(OUT), "lexnames.en.json")

# Which of WordNet's four part-of-speech files to read, and the index file
# that gives each of their words its senses in frequency order.
POS = {"noun": ("dict/data.noun", "dict/index.noun"),
       "verb": ("dict/data.verb", "dict/index.verb"),
       "adj": ("dict/data.adj", "dict/index.adj"),
       "adv": ("dict/data.adv", "dict/index.adv")}

_LEMMA_LINE = re.compile(r"^\d{8} ")
_WORD = re.compile(r"^[a-zA-Z]+$")

# The irregular English forms lib/mt.js's `stem` corrects before it strips a
# suffix -- copied from there, because a table built under a different set
# of stems is a table whose keys the aligner can never ask for.  Keep the two
# lists identical; `tests/smart/fn/core-whole-fetched.py` checks they agree.
_IRREGULAR_PAIRS = (
    "arose:arise arisen:arise ate:eat eaten:eat awoke:awake bade:bid began:begin "
    "begun:begin bent:bend bit:bite bitten:bite blew:blow blown:blow bore:bear "
    "born:bear borne:bear bought:buy bound:bind bred:breed brought:bring "
    "broke:break broken:break built:build burnt:burn came:come caught:catch "
    "chose:choose chosen:choose clung:cling crept:creep dealt:deal did:do "
    "done:do drank:drink drunk:drink drew:draw drawn:draw drove:drive "
    "driven:drive dug:dig dwelt:dwell fed:feed fell:fall fallen:fall felt:feel "
    "fled:flee flew:fly flown:fly fought:fight found:find forbade:forbid "
    "forgave:forgive forgot:forget forgotten:forget froze:freeze frozen:freeze "
    "gave:give given:give went:go gone:go got:get gotten:get grew:grow "
    "grown:grow ground:grind hung:hang heard:hear held:hold hid:hide "
    "hidden:hide kept:keep knelt:kneel knew:know known:know laid:lay led:lead "
    "leapt:leap learnt:learn left:leave lent:lend lay:lie lain:lie lit:light "
    "lost:lose made:make meant:mean met:meet mistook:mistake paid:pay "
    "rode:ride ridden:ride rang:ring rung:ring rose:rise risen:rise ran:run "
    "said:say saw:see seen:see sought:seek sold:sell sent:send shook:shake "
    "shaken:shake shone:shine shot:shoot showed:show shown:show shrank:shrink "
    "sang:sing sung:sing sank:sink sunk:sink sat:sit slept:sleep slid:slide "
    "slung:sling spoke:speak spoken:speak spent:spend spun:spin spat:spit "
    "sprang:spring stood:stand stole:steal stolen:steal stuck:stick "
    "stung:sting strode:stride struck:strike strove:strive swore:swear "
    "sworn:swear swept:sweep swam:swim swum:swim swung:swing took:take "
    "taken:take taught:teach tore:tear torn:tear told:tell thought:think "
    "threw:throw thrown:throw trod:tread understood:understand woke:wake "
    "woken:wake wore:wear worn:wear wove:weave woven:weave wept:weep won:win "
    "wound:wind wrote:write written:write men:man women:woman children:child "
    "feet:foot teeth:tooth mice:mouse geese:goose grey:gray").split(" ")
IRREGULAR = dict(p.split(":") for p in _IRREGULAR_PAIRS)


# A SHORT WORD KEEPS ITS e (the owner's answer W1 of 2026-12-11).  The last
# rule took the e off every word longer than three letters, so that make and
# making, hope and hoped share one key -- and so care, caring, cares and cared
# all became `car`, filed with car and cars (and dare/dar, share/shar,
# scare/scar, bare/bar, fare/far, hate/hat, note/not...).  Porter's answer:
# a word of one syllable that ends consonant-vowel-consonant (not s, w, x, y)
# keeps the e it has, and gets it back when -ing or -ed came off without a
# doubled consonant: care, caring, cared -> care; car, cars -> car; stopped
# -> stop (doubled), hoped -> hope, hopping -> hop; and after -es, which a
# z-word takes with its e: sizes -> size.  Not after an s, which would part
# bus from buses and gas from gases (case, cases -> cas, as before); and not
# where "our" became "or" (tour, touring -> tor, never tore).  Longer words
# lose the e as before (create, creating -> creat).  lib/mt.js runs the same
# rule.
SHORT_CVC = re.compile(r"^[^aeiou]*[^aeiou][aeiouy][^aeiouswxy]$")
# THE STEM RULES A TABLE WAS KEYED BY, written into it as `stem`.  A table
# built before the rule above (no `stem`: 1) keys care under `car` and make
# under `mak`; it is read through `keyed_now`, which gives each of its keys
# and words the stems they may be now (car -> car and care), so an installed
# table keeps every match it made until it is built again (Settings: get the
# synonyms again), and only a table built anew parts care from car.
STEM_RULES = 2


def _then_now(k):
    """The stems an old (rules 1) stem may be now: itself, and with its e
    back where the rule above keeps one."""
    return (k, k + "e") if len(k) >= 3 and SHORT_CVC.search(k) else (k,)


def keyed_now(doc):
    """The {stem: [stem, ...]} of a synonym file's document, keyed by the
    stem rules of today (see STEM_RULES).  lib/mt.js's synLoad does the
    same."""
    doc = doc or {}
    table = doc.get("synonyms") or {}
    if (doc.get("stem") or 1) >= STEM_RULES:
        return table
    out = {}
    for k, vs in table.items():
        now = [n for v in vs for n in _then_now(v)]
        for nk in _then_now(k):
            got = out.setdefault(nk, [])
            got.extend(n for n in now if n != nk and n not in got)
    return out


def stem(word):
    """The same word lib/mt.js's `stem(w, true)` would compute -- the key
    both the aligner's live matching and this table use.  Ported by hand,
    rule for rule; the two are checked against each other in tests/smart/fn/core-whole-*.py."""
    w = word.lower()
    w = re.sub(r"['’]s$", "", w)
    w = w.replace("'", "").replace("’", "")
    if len(w) < 3:
        return w
    if w in IRREGULAR:
        w = IRREGULAR[w]
    ours = re.sub(r"our(?=(s|ed|ing|ful|less)?$)", "or", w)
    short = ours == w                         # tour/tor is no cvc word: never toure
    w = ours
    w = re.sub(r"([^aeiou])tre(?=s?$)", r"\1ter", w)
    w = re.sub(r"is(?=(e|es|ed|ing|ation|ations)$)", "iz", w)
    s = w
    cut = False                               # -ing, -ed or -es came off
    if re.search(r"(ness|less)$", s) and len(s) > 6:
        s = s[:-4]
    elif re.search(r"ful$", s) and len(s) > 5:
        s = s[:-3]
    elif re.search(r"ies$", s) and len(s) > 4:
        s = s[:-3] + "y"
    elif re.search(r"ied$", s) and len(s) > 4:
        s = s[:-3] + "y"
    elif re.search(r"ing$", s) and len(s) > 5:
        s, cut = s[:-3], True
    elif re.search(r"ed$", s) and len(s) > 4:
        s, cut = s[:-2], True
    elif re.search(r"(ss|sh|ch|x|z)es$", s) and len(s) > 4:
        s, cut = s[:-2], True
    elif re.search(r"[^s]s$", s) and len(s) > 3:
        s = s[:-1]
    if s != w and re.search(r"([^aeiouls])\1$", s):
        s = s[:-1]
    elif cut and short and SHORT_CVC.search(s):
        s += "e"                              # car(ing), car(ed) -> care; siz(es) -> size
    if re.search(r"y$", s) and len(s) > 3:
        s = s[:-1] + "i"
    if re.search(r"e$", s) and len(s) > 3 and not (short and SHORT_CVC.search(s[:-1])):
        s = s[:-1]
    return s


def _archive():
    """Where the WordNet archive is downloaded to, beside the table it
    becomes (asked each time: a test points MT_DIR elsewhere)."""
    return os.path.join(MT_DIR, WORDNET_URL.rsplit("/", 1)[-1])


def _get(url, say=print, progress=None, cancel=None):
    """The archive's bytes.  DOWNLOADED TO A FILE, not into memory as it
    used to be, so that a cut line or Stop leaves what came for the next try
    to carry on from (lib/download.py); and a whole archive already here --
    left by a build that was stopped after its download -- is used as it
    is, WordNet 3.1 having been the same file since 2012.  get() deletes it
    once the table is written."""
    say("  %s" % url.rsplit("/", 1)[-1])
    dest = _archive()
    if not os.path.isfile(dest):
        try:
            download.fetch(url, dest, say=say, progress=progress,
                           cancel=cancel, headers={"User-Agent": UA},
                           timeout=180)
        except urllib.error.HTTPError as e:
            raise SystemExit("getsyn: could not download %s (%s)" % (url, e))
        except OSError as e:
            raise SystemExit("getsyn: could not download (%s).  What came "
                             "is kept: the next try carries on from there."
                             % e)
    else:
        say("    already here")
    with io.open(dest, "rb") as f:
        return f.read()


def _index_primary(text):
    """lemma -> the offset of its FIRST-listed synset, one WordNet index file.

    An index line is `lemma pos synset_cnt p_cnt [ptr...] sense_cnt
    tagsense_cnt offset [offset...]`; WordNet orders a lemma's offsets most
    frequent first, so the first one is the sense a reader meets the word in
    most often.  Skips a multiword lemma (`fall_back`): the aligner never
    builds one to look up."""
    out = {}
    for line in text.splitlines():
        if line.startswith((" ", "\t")) or not line.strip():
            continue
        toks = line.split()
        if len(toks) < 4:
            continue
        lemma = toks[0]
        if "_" in lemma or not _WORD.match(lemma):
            continue
        try:
            syn_cnt, p_cnt = int(toks[2]), int(toks[3])
        except ValueError:
            continue
        i = 4 + p_cnt
        if i + 1 >= len(toks):
            continue
        i += 2                                # sense_cnt, tagsense_cnt
        offsets = toks[i:i + syn_cnt]
        if offsets:
            out[lemma] = offsets[0]
    return out


def _synsets(text):
    """offset -> the synset's single-word lemmas, one WordNet data file.

    A data line is `offset lex_filenum pos w_cnt (word lex_id){w_cnt} p_cnt
    ... | gloss`; only the word list is read.  A multiword lemma
    (`about_face`) and one with an apostrophe or digit are dropped, because
    the aligner's tokens are never those either."""
    out = {}
    for line in text.splitlines():
        if not _LEMMA_LINE.match(line):
            continue
        toks = line.split(" | ", 1)[0].split(" ")
        offset = toks[0]
        w_cnt = int(toks[3], 16)
        words, idx = [], 4
        for _ in range(w_cnt):
            w = toks[idx]
            idx += 2
            if _WORD.match(w):
                words.append(w.lower())
        out[offset] = sorted(set(words))
    return out


def build_from(archive_bytes, say=print, progress=None, cancel=None):
    """The synonym table, from the WordNet tarball's bytes.  {stem: [stem,
    ...]}, sorted, every list a set of stems that share a first sense with
    the key -- see the module docstring for why both sides must agree.

    `progress(done, total, "build")` counts the bytes of the eight files
    read (each part of speech's data and index); `cancel` is asked between
    them (download.Cancelled).  Two or three seconds in all, so eight steps
    are fine enough."""
    with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode="r:gz") as tf:
        members = {m.name: m for m in tf.getmembers()}
        adjacency = collections.defaultdict(set)
        pairs = 0
        meter = download.Meter(progress, cancel, total=sum(
            members[n].size for pair in POS.values() for n in pair
            if n in members) or None)
        read = 0
        for pos, (data_name, index_name) in POS.items():
            meter.at(read)
            data_m, index_m = members.get(data_name), members.get(index_name)
            if data_m is None or index_m is None:
                raise SystemExit("getsyn: %s is missing %s or %s -- the "
                                 "archive's layout changed" % (WORDNET_URL, data_name, index_name))
            read += data_m.size + index_m.size
            data_text = tf.extractfile(data_m).read().decode("latin-1")
            index_text = tf.extractfile(index_m).read().decode("latin-1")
            primary = _index_primary(index_text)
            synsets = _synsets(data_text)
            say("  %-4s %d synsets, %d indexed words"
                % (pos, len(synsets), len(primary)))
            for offset, words in synsets.items():
                if len(words) < 2:
                    continue
                for a in words:
                    if primary.get(a) != offset:
                        continue
                    sa = stem(a)
                    for b in words:
                        if b == a or primary.get(b) != offset:
                            continue
                        sb = stem(b)
                        if sa != sb:
                            adjacency[sa].add(sb)
                            pairs += 1
    meter.end()
    say("  %d mutual first-sense pairs, %d stems" % (pairs, len(adjacency)))
    return {k: sorted(v) for k, v in sorted(adjacency.items())}


def _lex_table(tf, members):
    """{lex_filenum: class name} from the archive's `dict/lexnames` (lines of
    `NN<tab>noun.food<tab>1`), or LEXNAMES where it has none."""
    m = members.get("dict/lexnames")
    if m is None:
        return dict(enumerate(LEXNAMES))
    out = {}
    for line in tf.extractfile(m).read().decode("latin-1").splitlines():
        toks = line.split()
        if len(toks) >= 2 and toks[0].isdigit():
            out[int(toks[0])] = toks[1]
    return out or dict(enumerate(LEXNAMES))


def _first_offsets(text):
    """lemma -> the offset of its first-listed synset, every lemma of one
    WordNet index file (a multiword one too: `ice cream` is noun.food), lower
    case with spaces."""
    out = {}
    for line in text.splitlines():
        if line.startswith((" ", "\t")) or not line.strip():
            continue
        toks = line.split()
        try:
            syn_cnt, p_cnt = int(toks[2]), int(toks[3])
        except (IndexError, ValueError):
            continue
        offsets = toks[4 + p_cnt + 2:4 + p_cnt + 2 + syn_cnt]
        if offsets:
            out.setdefault(toks[0].replace("_", " ").lower(), offsets[0])
    return out


def _lex_files(text):
    """offset -> lex_filenum, one WordNet data file (the second field of a
    data line, two decimal digits)."""
    out = {}
    for line in text.splitlines():
        if not _LEMMA_LINE.match(line):
            continue
        toks = line.split(" ", 2)
        if len(toks) >= 2 and toks[1].isdigit():
            out[toks[0]] = int(toks[1])
    return out


def classes_from(archive_bytes, cancel=None):
    """{lemma: [class, ...]}: the class of each lemma's first sense in each
    part of speech, nouns first, each class once."""
    with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode="r:gz") as tf:
        members = {m.name: m for m in tf.getmembers()}
        names = _lex_table(tf, members)
        out = {}
        for pos, (data_name, index_name) in POS.items():
            download.check(cancel)
            data_m, index_m = members.get(data_name), members.get(index_name)
            if data_m is None or index_m is None:
                raise SystemExit("getsyn: %s is missing %s or %s -- the "
                                 "archive's layout changed" % (WORDNET_URL, data_name, index_name))
            lex = _lex_files(tf.extractfile(data_m).read().decode("latin-1"))
            first = _first_offsets(tf.extractfile(index_m).read().decode("latin-1"))
            for lemma, offset in first.items():
                name = names.get(lex.get(offset))
                if name and name not in out.setdefault(lemma, []):
                    out[lemma].append(name)
    return {k: v for k, v in sorted(out.items()) if v}


_LEX = {}


def lexnames():
    """{lemma: [class, ...]} of mt/lexnames.en.json, or {} where it is not
    built (an install whose synonym table is older than a0.8.0: getting the
    synonyms again builds it).  Read once per change of the file."""
    path = lex_out()
    try:
        st = os.stat(path)
    except OSError:
        return {}
    key = (path, st.st_mtime_ns, st.st_size)
    if _LEX.get("key") != key:
        try:
            with io.open(path, encoding="utf-8") as f:
                classes = json.load(f).get("classes")
        except (OSError, ValueError, AttributeError):
            classes = None
        _LEX.update(key=key, classes=classes if isinstance(classes, dict) else {})
    return _LEX["classes"]


def installed():
    return os.path.isfile(OUT)


def lexnames_installed():
    return os.path.isfile(lex_out())


def _write(path, doc):
    part = path + ".part"
    with io.open(part, "w", encoding="utf-8") as f:
        f.write(json.dumps(doc, separators=(",", ":"), ensure_ascii=False))
    os.replace(part, path)                    # atomic: a reader mid-fetch never sees a half file


def get(say=print, force=False, progress=None, cancel=None):
    """Fetch WordNet, build the table, write `mt/synonyms.en.json`.  Returns
    False without doing anything if the file is already there and `force`
    is not set -- the same rule getdict.py's `rebuild` button overrides.

    `progress(done, total, phase)` hears the download and then the build;
    `cancel` stops either (download.Cancelled), keeping what was downloaded
    and writing nothing: the table appears whole or not at all."""
    if installed() and lexnames_installed() and not force:
        return False
    os.makedirs(MT_DIR, exist_ok=True)
    say("  %s" % SOURCE)
    archive = _get(WORDNET_URL, say, progress=progress, cancel=cancel)
    table = build_from(archive, say, progress=progress, cancel=cancel)
    classes = classes_from(archive, cancel=cancel)
    say("  %d lemmas in WordNet's classes" % len(classes))
    built = time.strftime("%Y-%m-%d")
    _write(OUT, {"source": SOURCE, "licence": LICENCE, "built": built,
                 "stem": STEM_RULES, "synonyms": table})
    _write(lex_out(), {"source": SOURCE, "licence": LICENCE, "built": built,
                       "classes": classes})
    try:
        os.unlink(_archive())
    except FileNotFoundError:
        pass
    for path in (OUT, lex_out()):
        say("  %s, %.1f MB" % (os.path.relpath(path, ROOT), os.path.getsize(path) / 1e6))
    return True


def plan(force=False, *, probe=True):
    """What get(force=...) will cost, before anything is fetched: lib/
    download.py's plan() shape.  Nothing to fetch when the table is here
    and `force` is not set; otherwise the MEASURED archive, less whatever
    of it is here already, and the table built from it.  The sizes are
    known, so `probe` is never needed; it is taken for the same shape of
    call as the other downloaders' plan()."""
    if installed() and lexnames_installed() and not force:
        return download.plan(0, measured=False, kept=os.path.getsize(OUT)
                             + os.path.getsize(lex_out()), peak=0)
    dl, kept = MEASURED
    kept += LEX_MEASURED
    have = (os.path.getsize(_archive()) if os.path.isfile(_archive())
            else download.leftover(_archive()))
    return download.plan(dl, measured=True, kept=kept, have=have)


def discard():
    """Throw away a downloaded or half-downloaded archive left by a get()
    that was stopped.  Returns the bytes freed; the table is untouched."""
    dest, freed = _archive(), 0
    if os.path.isfile(dest):
        freed = os.path.getsize(dest)
        os.unlink(dest)
    freed += download.leftover(dest)
    download.discard(dest)
    for part in (OUT + ".part", lex_out() + ".part"):     # a write a kill cut short
        if os.path.isfile(part):
            freed += os.path.getsize(part)
            os.unlink(part)
    return freed


def remove(say=print):
    """Take the synonym table and WordNet's classes off disk (they are one
    download, and come and go together)."""
    gone = False
    for path in (OUT, lex_out()):
        if os.path.isfile(path):
            os.unlink(path)
            say("  removed %s" % os.path.relpath(path, ROOT))
            gone = True
    return gone


def status(say=print):
    if not installed():
        say("no synonym table -- python3 lib/getsyn.py to fetch it")
        return
    meta = json.load(io.open(OUT, encoding="utf-8"))
    say("%s -- %s entries, %.1f MB, built %s, %s"
        % (os.path.relpath(OUT, ROOT), "{:,}".format(len(meta.get("synonyms") or {})),
           os.path.getsize(OUT) / 1e6, meta.get("built", "?"), meta.get("source", "?")))
    if lexnames_installed():
        say("%s -- %s lemmas, %.1f MB" % (os.path.relpath(lex_out(), ROOT), "{:,}".format(len(lexnames())),
                                         os.path.getsize(lex_out()) / 1e6))
    else:
        say("no WordNet classes (%s) -- python3 lib/getsyn.py --rebuild to add them"
            % os.path.relpath(lex_out(), ROOT))


def main():
    p = argparse.ArgumentParser(prog="getsyn", description=__doc__.splitlines()[0])
    p.add_argument("--rebuild", action="store_true",
                   help="fetch WordNet again even if the table is already there")
    p.add_argument("--remove", action="store_true", help="take it off disk")
    a = p.parse_args()
    if a.remove:
        if not remove():
            print("nothing to remove")
        return 0
    if a.rebuild or not installed():
        get(force=a.rebuild)
    status()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
