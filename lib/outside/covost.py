#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""CoVoST 2's pairs: Persian, Catalan and Arabic, each with English, both ways.

WHAT IT IS (6.1).  Common Voice's read-aloud sentences and their translations,
"collected from professional translators" (Wang, Wu, Pino 2020, arXiv
2007.10310); CoVoST's data is CC0 (its README), and the sentences are Common
Voice's, CC0.  The authors' own files (`covost_v2.<src>_<tgt>.tsv`) give a
recording's name and the translation, not the sentence: that is only in Common
Voice's `validated.tsv`, now behind the Mozilla Data Collective's agreement,
which Parseh never touches.  So the sentence is read from the third-party copy
`fixie-ai/covost2` on Hugging Face (owner's decision, 2026-12-04), at a fixed
commit, and the authors' file stays the authority on the translation.

HOW IT IS READ.  The copy's Parquet files hold the recordings too (Persian into
English 1.68 GB, English into each language 13.8 GB), but Parquet keeps each
field apart and says in its footer where each is.  So only the footer and the
columns `file`, `sentence` and `translation` are fetched (httpparts.Remote);
`client_id`, `audio` and `id` never are, and no recording reaches the computer.
Measured 2026-12-04: see BYTES.

THE CHECKS, each counted for the report:
  * the copy's translation equals the one in the authors' file for the same
    recording (`not the authors' translation`), and a recording the authors'
    file does not name is not used (`not in CoVoST's own file`);
  * a Catalan sentence that a template wrote -- one of Common Voice's
    `frases_agenda.txt` or `wikidata_sentences.txt` -- is left out;
  * one row per distinct pair, whatever the number of recordings;
  * the sentence in its language's script, the translation not empty.

WITHOUT pyarrow (an install not yet updated; the app mode, if its Python
cannot have it) CoVoST is left out, and `available()` says why.
"""
import csv
import gzip
import io
import json
import os
import sys
import tarfile
import time

HERE = os.path.dirname(os.path.realpath(__file__))
if os.path.dirname(HERE) not in sys.path:
    sys.path.insert(0, os.path.dirname(HERE))
import outside                                     # noqa: E402
from outside import httpparts                      # noqa: E402

NAME = "CoVoST 2"
LICENCE = "CC0"
COPY = "fixie-ai/covost2"
COMMIT = "17c8c81e331e7a6929118121771a58c7ef7331d8"
BASE = "https://huggingface.co/datasets/%s/resolve/%s/" % (COPY, COMMIT)
OWN = "https://dl.fbaipublicfiles.com/covost/covost_v2.%s.tsv.tar.gz"
COLUMNS = ("file", "sentence", "translation")
LANGS = ("fa", "ca", "ar")
SPLITS = ("train", "validation", "test")
SHARDS = 8

# The authors' own files, read 2026-12-04 (Last-Modified 14 October 2020).
OWN_SHA256 = {
    "fa_en": "1882aea149ce2ae9c553c41c2b7b6c837c4fc648a1a381705107e91679198e17",
    "en_fa": "d255d629f604aa32ea06dbb612acf7602221bb0e05ad0d652ad0cf9ba6894532",
    "ca_en": "acbdbc2b365ac2d192f802b2df2b4796070044e6782193bd0eca5d08e514def1",
    "en_ca": "efbcd8fcc730ce3900adb274d0842ad65980a559de0a840d4a8bcbe94eabf774",
    "ar_en": "a8f7f8e393cc78aea1382e021bd6adf4ff75ee4ae96cddd96c80291fcc8c87cf",
    "en_ar": "cd780ad364b8b246b16cf76e4d8e14e21ca29e70b247a10856a923736e973122",
}
OWN_SIZE = {"fa_en": 3864623, "en_fa": 26148420, "ca_en": 5021926, "en_ca": 24167201,
            "ar_en": 109802, "en_ar": 25301304}

# The copy's Parquet files at COMMIT: (size, SHA-256) per config, split and
# shard, as Hugging Face's API listed them on 2026-12-04.  Filled from
# covost_files.json beside this module (24 files a config).
import json as _json                               # noqa: E402
with open(os.path.join(HERE, "covost_files.json"), encoding="utf-8") as _f:
    FILES = _json.load(_f)


def available():
    """(True, '') when pyarrow can be imported, else (False, the reason the
    pair's page gives)."""
    try:
        import pyarrow.parquet  # noqa: F401
        return True, ""
    except Exception:
        return False, ("CoVoST 2 is left out: its sentences are read with the Parquet "
                       "library (pyarrow), which this installation lacks. Settings, "
                       "Updating Parseh, adds it.")


def configs(code, gloss):
    """The copy's configs a pair reads, as (config, which side is the
    language learned): Persian with English reads `fa_en` (the sentence is
    Persian) and `en_fa` (the translation is), and so does English with
    Persian.  [] for a pair CoVoST does not have."""
    if code == "en" and gloss in LANGS:
        other = gloss
    elif gloss == "en" and code in LANGS:
        other = code
    else:
        return []
    learned_is_other = code == other
    a, b = "%s_en" % other, "en_%s" % other
    # in `xx_en` the sentence is xx; in `en_xx` the sentence is English
    return [(a, "sentence" if learned_is_other else "translation"),
            (b, "translation" if learned_is_other else "sentence")]


def file_url(config, split, shard):
    return BASE + "%s/%s-%05d-of-%05d.parquet" % (config, split, shard, SHARDS)


# ------------------------------------------------------------ the Parquet part
def column_ranges(meta, names):
    """[(start, length)] of the column chunks `names` in every row group."""
    out = []
    for g in range(meta.num_row_groups):
        rg = meta.row_group(g)
        for c in range(rg.num_columns):
            col = rg.column(c)
            if col.path_in_schema not in names:
                continue
            start = col.data_page_offset
            if col.has_dictionary_page and col.dictionary_page_offset is not None:
                start = min(start, col.dictionary_page_offset)
            out.append((start, col.total_compressed_size))
    return out


def joined(ranges, others, gap=64 << 10):
    """The column chunks `ranges` as few parts as possible: two chunks are one
    part where the bytes between them (under `gap`) hold no byte of another
    field.  The sentence and its translation lie 173 bytes apart in the copy
    (the page index between them, measured 4 December 2026): one request, not
    two, for every hundred recordings."""
    out = []
    for s, n in sorted(ranges):
        if out:
            ps, pn = out[-1]
            end = ps + pn
            if s - end <= gap and not any(a < s and end < a + m for a, m in others):
                out[-1] = (ps, max(pn, s + n - ps))
                continue
        out.append((s, n))
    return out


def read_columns(source, names=COLUMNS):
    """The columns `names` of one Parquet file as a list of dicts.  From an
    httpparts.Remote nothing else is fetched: first the last 8 bytes (the
    footer's length), then the footer, then exactly the chunks of these
    columns, adjacent ones as one request; every other byte the library
    asks for is answered with zeros and never crosses the line."""
    import pyarrow.parquet as pq
    if isinstance(source, httpparts.Remote):
        source.allow([(source.size - 8, 8)])
        source.seek(source.size - 8)
        tail = source.read(8)
        if tail[4:] != b"PAR1":
            raise outside.Refused("%s is not a Parquet file" % source.url.rsplit("/", 1)[-1])
        n = int.from_bytes(tail[:4], "little")
        source.allow([(source.size - 8 - n, n)])
        source.prefetch([(source.size - 8 - n, n + 8)], gap=0)
        source.seek(0)
    pf = pq.ParquetFile(source)
    schema = set(pf.schema_arrow.names)
    missing = [n for n in names if n not in schema]
    if missing:
        raise outside.Refused("%s has no field %s" % (COPY, ", ".join(missing)))
    if isinstance(source, httpparts.Remote):
        ranges = column_ranges(pf.metadata, set(names))
        paths = {pf.metadata.schema.column(i).path for i in range(pf.metadata.num_columns)}
        others = column_ranges(pf.metadata, paths - set(names))
        if any(a < s + n and s < a + m for a, m in ranges for s, n in others):
            raise outside.Refused("%s mixes its fields, so it was not read"
                                  % source.url.rsplit("/", 1)[-1])
        ranges = joined(ranges, others)
        source.allow(ranges)
        source.prefetch(ranges, gap=0)
    return pf.read(columns=list(names)).to_pylist()


def remote(config, split, shard, opener=None):
    size, sha = FILES[config]["%s-%d" % (split, shard)]
    return httpparts.Remote(file_url(config, split, shard), size=size, sha256=sha, opener=opener)


# ------------------------------------------------------------ the authors' file
def own_translations(path):
    """{recording file name: translation} out of the authors' .tsv.tar.gz."""
    out = {}
    with tarfile.open(path, "r:gz") as tar:
        for m in tar:
            if not m.isfile() or not m.name.endswith(".tsv"):
                continue
            f = io.TextIOWrapper(tar.extractfile(m), encoding="utf-8", newline="")
            for row in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
                if row.get("path"):
                    out[row["path"]] = (row.get("translation") or "").strip()
    return out


def unquote(text):
    '''A field left as the tab-separated file wrote it, wrapped in double quotes with every inner quote doubled
    (`"""We have killed him""-you and I."`), read back as the sentence it stands for (`"We have killed him"-you
    and I.`) -- fixes.md 22 `unquote`: 3 to 6 % of CoVoST's English, in the copy's `sentence` column and in the
    authors' file, which is read with QUOTE_NONE.  Only a field a writer would have quoted: wrapped whole, every
    inner quote doubled, and some reason to quote it (a doubled quote, a comma, a tab).  A sentence that is
    itself one quotation with none of these (`"Hello."`) keeps its marks.'''
    if len(text) < 2 or text[0] != '"' or text[-1] != '"':
        return text
    inner = text[1:-1]
    if '"' in inner.replace('""', ""):
        return text                                    # a lone quote inside: not a quoted field
    if '""' not in inner and "," not in inner and "\t" not in inner:
        return text
    return inner.replace('""', '"')


def _norm(text):
    return outside.clean(unquote(outside.clean(text)))


# ------------------------------------------------------------ the reader
def pairs(code, gloss, rows_of, own_of, templates=frozenset(), counts=None):
    """Yield outside.Pair for the pair (code, gloss), every check done.

    `rows_of(config)` yields the copy's rows ({file, sentence, translation})
    of a config; `own_of(config)` gives the authors' {recording: translation};
    `templates` the Catalan sentences a template wrote (cleaned).  Both are
    arguments so that a test reads fixtures and the fetch reads the network
    (`fetch_pairs` below)."""
    counts = counts if counts is not None else outside.Counts()
    seen = set()
    for config, learned in configs(code, gloss):
        own = own_of(config)
        src_lang = config.split("_")[0]
        for row in rows_of(config):
            counts.note("rows read")
            name = os.path.basename(row.get("file") or "")
            sentence = _norm(row.get("sentence"))
            trans = _norm(row.get("translation"))
            if name not in own:
                counts.leave("not in CoVoST's own file")
                continue
            if _norm(own[name]) != trans:
                counts.leave("not the authors' translation")
                continue
            if not sentence or not trans:
                counts.leave("empty")
                continue
            if src_lang == "ca" and sentence in templates:
                counts.leave("written by a template")
                continue
            src, dst = (sentence, trans) if learned == "sentence" else (trans, sentence)
            if not outside.in_script(code, src) or not outside.in_script(gloss, dst):
                counts.leave("not in the language's script")
                continue
            key = (src, dst)
            if key in seen:
                counts.leave("the same pair again (another recording)")
                continue
            seen.add(key)
            counts.take()
            yield outside.Pair(src, dst, "covost:%s:%s" % (config, name[:-4] if name.endswith(".mp3") else name),
                               credit(config, learned), outside.TATOEBA_LEVEL)


def credit(config, learned="sentence"):
    """What a pair of `config` asks to be named.  `studied`: which side of CoVoST's row the learner studies -- the
    Common Voice sentence ("sentence") or CoVoST's translation of it ("translation"); the credit line says it the
    right way round (outside.covost_credit, fixes.md 11)."""
    mine = learned == "translation"
    return {"collection": NAME, "licence": LICENCE,
            "translation": "Mozilla Common Voice, CC0" if mine else "CoVoST 2 (Wang, Wu, Pino, 2020), CC0",
            "sentence": "CoVoST 2 (Wang, Wu, Pino, 2020), CC0" if mine else "Mozilla Common Voice, CC0",
            "link": "https://github.com/facebookresearch/covost",
            "config": config, "studied": learned}


def studied_is_translation(code, gloss, ref):
    """Whether a CoVoST pair's `ref` (covost:<config>:<recording>) is of the half whose studied side is CoVoST's
    translation, for the pair (code, gloss): the half fixes.md 2 ranks down and 11 credits the other way round."""
    parts = (ref or "").split(":")
    if len(parts) < 3 or parts[0] != "covost":
        return False
    return dict(configs(code, gloss)).get(parts[1]) == "translation"


# ------------------------------------------------------------ English, read once
# Every `en_xx` config is the same English recordings with another language's
# translation: the English sentences (a map recording -> sentence, about 25 MB,
# 8 MB packed) are kept after the first of them is read whole, beside the corpus's
# downloads, and the next pair with English needs only the authors' own file for
# its translations (owner, 4 December 2026).  Tied to the copy's commit: another
# commit reads the copy again.  Removing it costs only the next read.
def english_path():
    import corpus
    return os.path.join(corpus.CORPUS_DIR, "_dl", "covost-en-sentences.%s.json.gz" % COMMIT[:12])


def english_here():
    return os.path.isfile(english_path())


def english_kept():
    """{recording file name: English sentence}, or None when none is kept here."""
    try:
        with gzip.open(english_path(), "rt", encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError, EOFError):
        return None
    if not isinstance(doc, dict) or doc.get("format") != 1 or doc.get("commit") != COMMIT:
        return None
    got = doc.get("sentences")
    return got if isinstance(got, dict) and got else None


def keep_english(sentences):
    p = english_path()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump({"format": 1, "commit": COMMIT, "sentences": sentences}, f, ensure_ascii=False)
    os.replace(tmp, p)


# what the copy's columns cost per config (measured 4 December 2026); the
# authors' own files are OWN_SIZE
COPY_BYTES = {"fa_en": 5_343_970, "en_fa": 45_170_445, "ca_en": 15_519_128, "en_ca": 42_965_354,
              "ar_en": 542_051, "en_ar": 44_137_761}


def copy_bytes(code, gloss):
    """The copy's bytes a pair still has to read: an `en_xx` config costs nothing
    once the English sentences are kept here."""
    return sum(COPY_BYTES[c] for c, _l in configs(code, gloss)
               if not (c.startswith("en_") and english_here()))


def fetch_pairs(code, gloss, workdir, counts=None, say=None, cancel=None, meter=None):
    """The network side of pairs(): the authors' files and the copy's columns,
    each checked against its digest.  `meter` (a dict) is told the bytes and
    seconds each config cost."""
    ok, why = available()
    if not ok:
        raise outside.Refused(why)
    from outside import commonvoice
    templates = frozenset()
    if any(c.startswith("ca_") or c == "en_ca" for c, _l in configs(code, gloss)):
        templates = commonvoice.template_sentences(workdir, say=say)

    owns = {}

    def own_of(config):
        if config not in owns:
            with outside.fetched(OWN % config, workdir, "covost_v2.%s.tsv.tar.gz" % config,
                                 sha256=OWN_SHA256[config], say=say, cancel=cancel,
                                 size=OWN_SIZE[config]) as p:
                owns[config] = own_translations(p)
        return owns[config]

    def rows_of(config):
        t0, got = time.time(), 0
        english = config.startswith("en_")
        kept = english_kept() if english else None
        if kept:
            # the English sentences read before, the translations from the authors' own file: the
            # copy's link of a recording to its sentence was checked when they were read
            if say:
                say("    %s: the English sentences kept from an earlier read" % config)
            for name, trans in own_of(config).items():
                sentence = kept.get(name)
                if sentence:
                    yield {"file": name, "sentence": sentence, "translation": trans}
            if meter is not None:
                meter[config] = {"bytes": 0, "seconds": round(time.time() - t0, 1)}
            return
        sentences = {} if english else None
        for split in SPLITS:
            for shard in range(SHARDS):
                if cancel is not None and cancel.is_set():
                    import download
                    raise download.Cancelled()
                f = remote(config, split, shard)
                rows = read_columns(f)
                got += f.bytes
                if say:
                    say("    %s %s %d/%d: %d rows, %s" % (config, split, shard + 1, SHARDS,
                                                         len(rows), _mb(f.bytes)))
                if sentences is not None:
                    for r in rows:
                        n = os.path.basename(r.get("file") or "")
                        if n and r.get("sentence"):
                            sentences[n] = r["sentence"]
                yield from rows
        if sentences:
            keep_english(sentences)           # only once every file of the config was read whole
        if meter is not None:
            meter[config] = {"bytes": got, "seconds": round(time.time() - t0, 1)}

    yield from pairs(code, gloss, rows_of, own_of, templates, counts)


def _mb(n):
    return "%.1f MB" % (n / 1e6)
