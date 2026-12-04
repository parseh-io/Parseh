#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Global Storybooks' CC BY stories, paired page by page: every language.

WHERE (6.2).  The Global African Storybook Project keeps one Markdown file per
story and language: `# title`, `##` before each page, and at the end the
lines `* License: [CC-BY]`, `* Text:`, `* Illustration:`, `* Translation:`,
`* Language:`.  Three of its repositories hold the languages Parseh reads:

  * `global-asp/global-asp`: the translations (Persian 36 stories marked
    CC BY, Hindi 31, Arabic 30, Catalan 4, German 35, Spanish 36, Italian 30,
    Japanese 33, Turkish 30, Chinese 54) -- and no English;
  * `global-asp/sbc-source`: Storybooks Canada's 40 stories in 30 languages,
    English among them (29 marked CC BY); its Persian and Arabic carry the
    short-vowel marks;
  * `global-asp/asp-source`: the African Storybook Project's own texts,
    English among them -- the English of the global-asp stories numbered
    after Storybooks Canada's forty (found 2026-12-04: of Persian's 36 CC BY
    stories, 29 have their English in sbc-source and all 36 in asp-source).

Each is fetched as the archive of one commit (codeload, 0.7 to 1.5 MB) and
checked by CONTENT: the SHA-256 of its story files' paths and bytes
(`content_digest`), written below, so that GitHub compressing its archive
another way one day does not refuse the same stories.

ONLY FILES MARKED `[CC-BY]` (the story pages say CC BY 3.0), both sides: two
thirds of the easiest stories are non-commercial and stay out.  People
translated them in writing (global-asp/guidelines-process: "none of the
stories on any of the Global Storybooks websites have been translated
automatically").

PAIRING is by story number and page.  A page with one sentence on each side
is a pair; with the same number of sentences on both sides they pair in
order; otherwise the page is one unit if both sides fit the length range,
and is left out if not.  A story whose two files have a different number of
pages is left out whole: its pages cannot be told apart.

WHICH COPY: where a story is in both global-asp and sbc-source, global-asp's
is read (its Persian and Arabic are written without the short-vowel marks, as
Tatoeba's are).  English: sbc-source, then asp-source.

CREDIT per sentence: the story's title, its author, illustrator and
translator, African Storybook as the source, CC BY 3.0 (African Storybook's
terms: "you must list these people and their contribution").
"""
import hashlib
import os
import re
import sys
import tarfile

HERE = os.path.dirname(os.path.realpath(__file__))
if os.path.dirname(HERE) not in sys.path:
    sys.path.insert(0, os.path.dirname(HERE))
import outside                                     # noqa: E402

NAME = "Global Storybooks"
LICENCE = "CC BY 3.0"
SOURCE = "African Storybook"

# (repository, commit, content digest), read 2026-12-04
REPOS = {
    "global-asp": ("global-asp/global-asp", "788ac05f83790a9fda27dfa8f2d449808ed1825e",
                   "dc80d9821575eb074e86a37c5ee8637cabcdeead36687ac541fd654d45fbb782"),
    "sbc-source": ("global-asp/sbc-source", "be28dab38ac55e8eb2185edb6631b11615d02185",
                   "75fc581c5fe060cce661d6fa6de720066c538d88f6bc7156702d7b84819689bd"),
    "asp-source": ("global-asp/asp-source", "b5c3d5b2266ad936e5f20fa878e839b32b02b4ba",
                   "c45cccc57e88bdee3476be7bb78478d46f23d22aa5d6ea7a3f58c0446e14fab3"),
}
# where a language's stories are looked for, in order
TRANSLATED = ("global-asp", "sbc-source")
ENGLISH = ("sbc-source", "asp-source")

_META = re.compile(r"^\*\s*([A-Za-z]+)\s*:\s*(.*?)\s*$")


def archive_url(repo):
    slug, commit, _d = REPOS[repo]
    return "https://codeload.github.com/%s/tar.gz/%s" % (slug, commit)


def story_url(repo, lang, name):
    slug, commit, _d = REPOS[repo]
    return "https://github.com/%s/blob/%s/%s/%s" % (slug, commit, lang, name)


# ------------------------------------------------------------ one story
def parse(text):
    """{title, pages: [text], meta: {License, Text, Illustration, Translation,
    Language, ...}} of one story's Markdown.  A page's lines are joined (the
    English of asp-source keeps the PDF's line breaks)."""
    title, pages, meta = "", [], {}
    cur = None
    for line in text.splitlines():
        s = line.strip()
        if not title and s.startswith("# "):
            title = outside.clean(s[2:])
            continue
        if s == "##":
            cur = []
            pages.append(cur)
            continue
        m = _META.match(s)
        if m and m.group(1)[:1].isupper():
            meta[m.group(1)] = m.group(2)
            continue
        if cur is not None and s:
            cur.append(s)
    pages = [outside.clean(" ".join(p)) for p in pages]
    while pages and not pages[-1]:
        pages.pop()
    return {"title": title, "pages": pages, "meta": meta}


def is_cc_by(story):
    return story["meta"].get("License", "").strip() == "[CC-BY]"


def number_of(name):
    m = re.match(r"(\d{4})_", os.path.basename(name))
    return m.group(1) if m else None


# ------------------------------------------------------------ the archives
def read_archive(path, langs):
    """{lang: {number: (file name, text)}} of an archive's story files in
    `langs`, and the digest of every story file it holds (any language)."""
    out = {l: {} for l in langs}
    files = []
    with tarfile.open(path, "r:gz") as tar:
        for m in tar:
            if not m.isfile() or not m.name.endswith(".md"):
                continue
            parts = m.name.split("/")
            if len(parts) != 3:            # <repo>-<commit>/<lang>/<story>.md
                continue
            _top, lang, name = parts
            if number_of(name) is None:
                continue
            data = tar.extractfile(m).read()
            files.append(("%s/%s" % (lang, name), data))
            if lang in out:
                out[lang][number_of(name)] = (name, data.decode("utf-8", "replace"))
    return out, content_digest(files)


def content_digest(files):
    """SHA-256 over the story files, sorted by path: path, NUL, bytes, NUL."""
    h = hashlib.sha256()
    for p, data in sorted(files):
        h.update(p.encode("utf-8") + b"\0" + data + b"\0")
    return h.hexdigest()


# ------------------------------------------------------------ pairing
def default_fits(code, text):
    return 3 <= outside.word_count(code, text) <= 20


def pair_pages(code, gloss, src_pages, dst_pages, counts, fits=default_fits):
    """[(i, j, src, dst)] for one story's pages: page i's sentence j (or the
    whole page, j = 0)."""
    out = []
    for i, (a, b) in enumerate(zip(src_pages, dst_pages), 1):
        if not a or not b:
            counts.leave("a page with no text on one side")
            continue
        sa, sb = outside.split_sentences(a), outside.split_sentences(b)
        if len(sa) == len(sb):
            counts.note("pages paired sentence by sentence")
            for j, (x, y) in enumerate(zip(sa, sb), 1):
                out.append((i, j if len(sa) > 1 else 0, x, y))
        elif fits(code, a) and fits(gloss, b):
            counts.note("pages paired whole")
            out.append((i, 0, a, b))
        else:
            counts.leave("a page whose sentences do not pair and is too long to be one")
    return out


def credit(story, other, repo, lang, name, other_repo, other_lang, other_name):
    """What a sentence of this story must say: title, author, illustrator,
    translator (whichever side was translated), source, licence, links."""
    tr = story["meta"].get("Translation") or other["meta"].get("Translation") or ""
    return {"collection": NAME, "licence": LICENCE, "source": SOURCE,
            "title": story["title"], "title_other": other["title"],
            "author": story["meta"].get("Text", ""),
            "illustrator": story["meta"].get("Illustration", ""),
            "translator": tr,
            "link": story_url(repo, lang, name),
            "link_other": story_url(other_repo, other_lang, other_name)}


def pairs_from(code, gloss, stories, counts=None, fits=default_fits, ref="story"):
    """Yield outside.Pair from `stories`: {lang: {number: (repo, name, text)}}
    already chosen (one copy per language and number)."""
    counts = counts if counts is not None else outside.Counts()
    src_all, dst_all = stories.get(code, {}), stories.get(gloss, {})
    for num in sorted(src_all):
        repo, name, text = src_all[num]
        story = parse(text)
        if not is_cc_by(story):
            counts.leave("a story not marked CC BY")
            continue
        if num not in dst_all:
            counts.leave("a story with no %s text" % gloss)
            continue
        orepo, oname, otext = dst_all[num]
        other = parse(otext)
        if not is_cc_by(other):
            counts.leave("a story whose %s text is not marked CC BY" % gloss)
            continue
        if len(story["pages"]) != len(other["pages"]):
            counts.leave("a story whose two texts have a different number of pages")
            continue
        counts.note("stories paired")
        cred = credit(story, other, repo, code, name, orepo, gloss, oname)
        for i, j, a, b in pair_pages(code, gloss, story["pages"], other["pages"], counts, fits):
            if not outside.in_script(code, a) or not outside.in_script(gloss, b):
                counts.leave("not in the language's script")
                continue
            counts.take()
            yield outside.Pair(a, b, "%s:%s:%d.%d" % (ref, num, i, j), cred, outside.TATOEBA_LEVEL)


def choose(archives, code, gloss):
    """{lang: {number: (repo, name, text)}}: for each language and story the
    first copy in the order TRANSLATED (or ENGLISH for English)."""
    out = {}
    for lang in (code, gloss):
        order = ENGLISH if lang == "en" else TRANSLATED
        got = {}
        for repo in order:
            for num, (name, text) in archives.get(repo, {}).get(lang, {}).items():
                got.setdefault(num, (repo, name, text))
        out[lang] = got
    return out


def fetch_pairs(code, gloss, workdir, counts=None, say=None, cancel=None, fits=default_fits):
    """The network side: each repository's archive at its commit, checked by
    its content digest, read, deleted."""
    archives = {}
    for repo in sorted(set(TRANSLATED) | set(ENGLISH)):
        with outside.fetched(archive_url(repo), workdir, "%s.tar.gz" % repo, say=say,
                             cancel=cancel) as p:
            got, digest = read_archive(p, (code, gloss))
        if digest != REPOS[repo][2]:
            raise outside.Refused("the stories of %s are not the ones this Parseh was written "
                                  "for, so they were not used" % REPOS[repo][0])
        archives[repo] = got
    yield from pairs_from(code, gloss, choose(archives, code, gloss), counts, fits)
