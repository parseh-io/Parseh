#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""English Wikivoyage's phrasebooks: every language that has one.

WHERE (6.4).  The page `<Language> phrasebook`, its wikitext at a fixed
revision (`index.php?title=...&action=raw&oldid=<revision>`), one page a
language, fetched once, its SHA-256 written below.  Licence (Wikivoyage:
Copyleft): "All written contributions to Wikivoyage are and must be licensed
under Creative Commons Attribution-ShareAlike 4.0".  Credit, as its page on
re-use says: "simply providing a link back to the Wikivoyage page".

WHAT IS TAKEN.  The phrase list only (from the first level-2 heading that
names phrases to the next level-2 heading), and in it an entry that has the
phrase in the language's own script and its English, with two words or more
in the language learned.  Left out, each counted: an entry with only a
transliteration, a one-word entry, an entry with a blank to fill ("My name is
______"), an entry with no English.  The pronunciation is never used.  An
infobox (the signs, a side note) is skipped whole.  Where an entry gives
several phrasings (formal, informal, to a man, to a woman), each is a pair
with the same English.  Both directions: the same entries serve the English
packs.

THE PAGES ARE WRITTEN THREE WAYS, all read here: a definition list (`; English
: phrase`, or `; English` with `: phrase` lines under it), a bold label
(`'''English''': phrase`, the Egyptian Arabic page) and a table with an
English column (the Hindi page).

A VARIETY GETS ONLY WHAT IS WRITTEN IN IT (decided): the Egyptian Arabic
pair takes the Egyptian Arabic phrasebook and nothing else from outside.
Read 2026-12-04: its entries are written in Arabic script beside their
transliteration (`kowayyes shokràn كويس شكرا`).
"""
import hashlib
import os
import re
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
if os.path.dirname(HERE) not in sys.path:
    sys.path.insert(0, os.path.dirname(HERE))
import outside                                     # noqa: E402

NAME = "Wikivoyage"
LICENCE = "CC BY-SA 4.0"
SITE = "https://en.wikivoyage.org"

# key -> (page title, revision, SHA-256 of the raw wikitext), read 2026-12-04
PAGES = {
    "fa": ("Persian phrasebook", 5218059, "668afc3182c6514c67f2544232d3776354e4c570391338b5db6958b76c99ec7f"),
    "hi": ("Hindi phrasebook", 5347102, "d01454db8ac9c765a2e5b4f0f09280fabd8b8e1b1c0df3424461c097a9fde6a7"),
    "ca": ("Catalan phrasebook", 5434398, "c732b051bd2cc72bec3c75f4c490f113fe36ca915a9eed39f58d04a537f633bd"),
    "ar": ("Arabic phrasebook", 5226910, "6978ae8e9c7f40a4bd04445f0502dab6c45a4d8a2bb8e869e8d8c250c4fda2fa"),
    "ar.egy": ("Egyptian Arabic phrasebook", 5299328, "8a3a26b88dd74c3f1efeadeef746656c86d2aff346d00a1269a5c1376290a08d"),
    "it": ("Italian phrasebook", 5418579, "d55dab53d6120add0baae0165b81f4647d34c3ae4478244bf53baf5aa891e553"),
    "ja": ("Japanese phrasebook", 5445766, "cd1719be0bf641c0ba9aa9148e4f4fac458d0c421b6952a5dc601714ef3d066c"),
    "fr": ("French phrasebook", 5384205, "dce0ce1de1a8134c5e106d8e49203308b3f5a28bd64c9487ff03e19e8bcaf4c0"),
    "de": ("German phrasebook", 5414210, "8bb262363a67452af82378d81393557ac29bb17d7b1384b412563c7331b4686d"),
    "tr": ("Turkish phrasebook", 5301618, "b0e4b33a561e334b6ec50cc590344097b73ca0d3d7452175d3452e654b564187"),
    "es": ("Spanish phrasebook", 5294839, "351d52c44b45161d4479f067491a3de631c201ad58e8daca2ec8e5a721061cda"),
    "zh": ("Chinese phrasebook", 5445525, "17c5b65edd27a17c42bc427c4de678cb242507a552a3994a80ea9b0a549af0a6"),
}


def page_for(code, gloss):
    """(the key whose phrasebook serves this pair, its page) or None.  Every
    phrasebook is glossed in English; a variety takes its own page only, and
    a variety with none takes nothing."""
    if gloss == "en" and code in PAGES:
        return code, PAGES[code]
    if code == "en" and gloss in PAGES:
        return gloss, PAGES[gloss]
    return None


def raw_url(title, revision):
    return "%s/w/index.php?title=%s&action=raw&oldid=%d" % (SITE, title.replace(" ", "_"), revision)


def page_url(title, revision):
    return "%s/w/index.php?title=%s&oldid=%d" % (SITE, title.replace(" ", "_"), revision)


def credit(title, revision):
    return {"collection": NAME, "licence": LICENCE, "title": title,
            "link": "%s/wiki/%s" % (SITE, title.replace(" ", "_")),
            "revision": page_url(title, revision)}


# ------------------------------------------------------------ the wikitext
_HEAD2 = re.compile(r"^==([^=].*?)==\s*$")
_LANG = re.compile(r"\{\{\s*[Ll]ang\s*\|\s*([A-Za-z-]+)\s*\|([^{}]*)\}\}")
_TEMPLATE = re.compile(r"\{\{[^{}]*\}\}")
_ITALIC = re.compile(r"''+(.*?)''+")
_PAREN = re.compile(r"\([^()]*\)")
_TAG = re.compile(r"<[^>]+>")
_LINK = re.compile(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]")
_BLANK = re.compile(r"__|~|\.\.\.|…|\bX\b")
# words to choose among: options (`American/British`), optional words in
# brackets (`[well]`), or plain words in parentheses that are not a note
_CHOOSE = re.compile(r"(?<![:/])/(?!/)|\[")
_NOTE = re.compile(r"\b(formal|informal|polite|impolite|plural|singular|male|female|man|woman|men|women|"
                   r"group|elder|lit|literally|meal|to an?|when|if|getting attention|begging pardon|"
                   r"answering|only|used|said|speaker|addressing|response|reply|colloquial|slang|rude|"
                   r"common|less|more|very|also|or|e\.g)\b", re.I)
_SPACE_PUNCT = re.compile(r"\s+([.?!,;:])")


def phrase_list(text):
    """The lines of the phrase list, infoboxes and tables' markup kept for
    the table reader, infoboxes removed."""
    lines, on = [], False
    for line in text.splitlines():
        m = _HEAD2.match(line.strip())
        if m:
            name = m.group(1).strip().lower()
            if on:
                break
            on = "phrase" in name
            continue
        if on:
            lines.append(line)
    return _drop_infoboxes("\n".join(lines))


def _drop_infoboxes(text):
    out, i = [], 0
    while True:
        j = text.lower().find("{{infobox", i)
        if j < 0:
            out.append(text[i:])
            break
        out.append(text[i:j])
        depth, k = 0, j
        while k < len(text):
            if text.startswith("{{", k):
                depth += 1
                k += 2
            elif text.startswith("}}", k):
                depth -= 1
                k += 2
                if depth == 0:
                    break
            else:
                k += 1
        i = k
    return "".join(out)


def entries(text):
    """[(english, phrase side)] of the phrase list, in the page's order:
    the raw phrase side, still holding transliterations and notes."""
    body = phrase_list(text)
    out = []
    lines = body.splitlines()
    i = 0
    table = None
    while i < len(lines):
        s = lines[i].strip()
        i += 1
        if s.startswith("{|"):
            table = {"head": [], "row": [], "rows": []}
            continue
        if table is not None:
            if s.startswith("|}"):
                if table["row"]:
                    table["rows"].append(table["row"])
                out += _table_entries(table)
                table = None
            elif s.startswith("!"):
                table["head"] += [c.strip() for c in s[1:].split("!!")]
            elif s.startswith("|-"):
                if table["row"]:
                    table["rows"].append(table["row"])
                table["row"] = []
            elif s.startswith("|"):
                table["row"] += [c.strip() for c in s[1:].split("||")]
            continue
        if s.startswith(";"):
            head = s.lstrip(";").strip()
            # `; English : phrase` -- the first colon outside a template
            eng, rest = _split_colon(head)
            if rest:
                out.append((eng, rest))
            while i < len(lines) and lines[i].strip().startswith(":"):
                out.append((eng, lines[i].strip().lstrip(":").strip()))
                i += 1
            continue
        m = re.match(r"^(?:<br\s*/?>\s*)?'''(.+?)'''\s*:\s*(.+)$", s)
        if m:
            out.append((m.group(1), m.group(2)))
    return [(e, p) for e, p in out if p]


def _split_colon(text):
    depth = 0
    for k, ch in enumerate(text):
        if text.startswith("{{", k):
            depth += 1
        elif text.startswith("}}", k):
            depth -= 1
        elif ch == ":" and depth == 0 and not text[k - 1:k + 2] == "://":
            return text[:k].strip(), text[k + 1:].strip()
    return text.strip(), ""


def _table_entries(table):
    head = [h.lower() for h in table["head"]]
    if "english" not in head:
        return []
    e = head.index("english")
    out = []
    for row in table["rows"]:
        if len(row) > e:
            out.append((row[e], " ".join(c for k, c in enumerate(row) if k != e)))
    return out


def choosing(english_raw):
    """Whether the English offers words to choose among (`/`, `[well]`, or
    `(overseas)`: words in plain brackets that are no note on the phrase)."""
    t = _ITALIC.sub(" ", _TEMPLATE.sub(" ", english_raw))
    if _CHOOSE.search(t):
        return True
    return any(not _NOTE.search(m.group(0)) for m in _PAREN.finditer(t))


def english_of(text):
    """The English side, plain: no markup, no note in parentheses."""
    t = _LINK.sub(r"\1", text)
    t = _TAG.sub(" ", t)
    t = _TEMPLATE.sub(" ", t)
    t = _ITALIC.sub(" ", t)
    t = _PAREN.sub(" ", t)
    t = t.replace("'''", "")
    return outside.clean(_SPACE_PUNCT.sub(r"\1", outside.clean(t)))


def phrasings(code, text):
    """The phrase side's phrasings in the language learned: [str], each
    plain.  In a language with a script of its own, the runs of that
    script (a transliteration beside it is dropped); in Chinese the first run
    of a group (the simplified, before the traditional in brackets); in a
    language written in the Latin alphabet, the text less pronunciations
    (in italics) and notes (in brackets), split at OR, / and ;."""
    import languages
    L = languages.get(code)
    t = _LANG.sub(lambda m: "" if m.group(1).lower().endswith("-latn") else m.group(2), text)
    t = _LINK.sub(r"\1", t)
    t = t.replace("&nbsp;", " ").replace("&ndash;", " - ").replace("&mdash;", " - ")
    groups = re.split(r"<br\s*/?>|\s+OR\s+|\s/\s|;|(?<=\))\s*," +
                      ("" if L.chars else r"|\s+or\s+"), t)
    out = []
    for g in groups:
        g = _TAG.sub(" ", g)
        if L.chars:
            g = _ITALIC.sub(" ", g)
            rx = re.compile(r"[%s][%s\s‌،؟۔.,!?:'\"«»、。！？，0-9]*"
                            % (L.chars, L.chars))
            runs = [r.strip(" ,:'\"") for r in rx.findall(g)]
            runs = [r for r in runs if any(c.isalpha() for c in r)]
            if code == "zh":
                runs = runs[:1]
            for r in runs:
                bits = [b.strip() for b in re.split(r"[,\u060c\u3001]", r) if b.strip()]
                # `सुबह, सवेरा`: two words for one thing, each one word
                if len(bits) > 1 and all(outside.word_count(code, b) < 2 for b in bits):
                    out += bits
                else:
                    out.append(r)
        else:
            g = _ITALIC.sub(" ", g)
            g = _PAREN.sub(" ", g)
            g = _TEMPLATE.sub(" ", g)
            g = g.replace("'''", "")
            g = outside.clean(_SPACE_PUNCT.sub(r"\1", outside.clean(g)))
            g = re.sub(r"\s+(literally|lit\.|abbreviation|abbr\.)(\s.*)?$", "", g)
            # a note after the phrase, in plain text: `Hola. For the formal ...`
            m = re.match(r"^(.+?[.?!])\s+[A-Z(].*$", g)
            if m and _CHOOSE.search(g) is None:
                g = m.group(1)
            if g:
                out.append(g.strip(" ,"))
    seen, uniq = set(), []
    for p in out:
        p = outside.clean(p)
        if p and p not in seen:
            seen.add(p)
            uniq.append(p)
    return uniq


def pairs_from(code, gloss, text, title, revision, counts=None):
    """Yield outside.Pair out of one phrasebook's wikitext."""
    counts = counts if counts is not None else outside.Counts()
    lang = code if gloss == "en" else gloss
    base = lang.split(".")[0]
    cred = credit(title, revision)
    seen = set()
    for n, (eng_raw, phrase_raw) in enumerate(entries(text), 1):
        counts.note("entries read")
        eng = english_of(eng_raw)
        if not eng or not any(c.isalpha() for c in eng):
            counts.leave("an entry with no English")
            continue
        if _BLANK.search(eng) or _BLANK.search(_ITALIC.sub(" ", phrase_raw)):
            counts.leave("an entry with a blank to fill")
            continue
        if choosing(eng_raw):
            counts.leave("an entry with words to choose among")
            continue
        found = phrasings(base, phrase_raw)
        found = [p for p in found if outside.in_script(base, p)]
        if any(_CHOOSE.search(p) for p in found):
            counts.leave("an entry with words to choose among")
            continue
        if not found:
            counts.leave("an entry with only a transliteration")
            continue
        for k, p in enumerate(found, 1):
            if outside.word_count(base, p) < 2:
                counts.leave("a one-word entry")
                continue
            if not outside.in_script("en", eng):
                counts.leave("an entry with no English")
                continue
            src, dst = (p, eng) if gloss == "en" else (eng, p)
            if (src, dst) in seen:
                counts.leave("the same entry again")
                continue
            seen.add((src, dst))
            counts.take()
            yield outside.Pair(src, dst, "phrasebook:%s:%d:%d.%d" % (lang, revision, n, k), cred,
                               outside.PHRASEBOOK)


def fetch_pairs(code, gloss, workdir=None, counts=None, say=None, cancel=None):
    """The network side: one page's wikitext at its revision, checked."""
    got = page_for(code, gloss)
    if got is None:
        return
    _key, (title, revision, sha) = got
    if say:
        say("    %s, revision %d" % (title, revision))
    data = outside.get_bytes(raw_url(title, revision), sha256=sha, limit=4 << 20)
    yield from pairs_from(code, gloss, data.decode("utf-8"), title, revision, counts)


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
