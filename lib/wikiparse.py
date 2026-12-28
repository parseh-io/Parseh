# SPDX-License-Identifier: GPL-3.0-or-later
"""PARSEH'S OWN READER OF A WIKTIONARY EDITION'S DUMP (a0.8.7, the local-glossing brief B2), for the editions
kaikki.org does not extract: Persian now; Hindi, Arabic and Catalan as recipes of the same engine.

ONE ENGINE, A RECIPE PER EDITION.  Nothing here knows Persian.  An edition's habits -- which heading opens its
language, which headings are parts of speech, where idioms are written and how their meaning is marked, how a
pronunciation is written, what a label looks like -- are rules in lib/lang/<code>.ownwiki.json, and the engine
applies them: a page becomes the language's entries, written through lib/owndict.py's Writer into the same tables a
ready extract becomes.

TOLERANT.  A volunteer edition has two or three heading styles, pages pasted from an old dictionary, headings in
the wrong place, definitions with no heading at all.  The engine reads what it recognises and counts what it does
not: every page ends in one outcome (the YIELD, kept in the built file's meta and shown on the page), and a sample of
the pages it could not read is kept beside the counts so the next recipe can be written from them.

NEVER READ AS A MEANING: the translations sections.  Many pages carry long unsorted lists of English words there,
which are not to be trusted (the brief): no line under such a heading becomes a sense, an example or a related word.
UNSORTED (off) keeps a page's English list apart, in a table of its own (owndict.unsorted), as a WITNESS only: a word
of it the sentence's own translation also uses may confirm a chunk's meaning there, never give one (a0.8.7).

A TEMPLATE IS NEVER DROPPED SILENTLY (a0.8.8).  {{l|fa|درود}} IS the word درود: taken out, سلام's definition ended
in "و ، .".  Each template of a line is read by the first of these that knows it (template_rule): the recipe's
`templates`; its `template_patterns` (names by a regular expression); its `templates_out` (references, boxes); COMMON
below, the names every edition borrowed from the English Wiktionary.  One that none knows leaves HOLE where it stood,
is counted in the yield (`unknown_templates`), and mend() decides what a reader may still be shown.  A line with no
template is read exactly as it was.

Standard library only: the dump is bz2 XML, read as it streams, a page at a time.
"""
import bz2
import json
import os
import random
import re
import sys
import xml.etree.ElementTree as ET

# THE UNSORTED LISTS (a0.8.7, the coordinator's witness measure): off -- a built file is as before
UNSORTED = False

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)

_HEADING = re.compile(r"^(={1,6})\s*(.*?)\s*\1\s*$")
_FILE = re.compile(r"\[\[\s*(?:file|image|تصویر|پرونده|چیز|فایل|ملف|صورة|चित्र|fitxer|imatge)\s*:[^\[\]]*(?:\[\[[^\]]*\]\][^\[\]]*)*\]\]", re.I)
_CAT = re.compile(r"\[\[\s*(?:رده|category|श्रेणी|تصنيف|categoria)\s*:\s*([^\]|]+)", re.I)
_REF = re.compile(r"<ref[^>/]*/>|<ref[^>]*>.*?</ref>", re.S | re.I)
_TAG = re.compile(r"<[^<>]{1,200}>")
_TEMPLATE = re.compile(r"\{\{[^{}]*\}\}")
_LINK = re.compile(r"\[\[([^\[\]|]*\|)?([^\[\]]*)\]\]")
_EXTLINK = re.compile(r"\[(?:https?:)?//[^\s\]]+\s*([^\]]*)\]")
_QUOTES = re.compile(r"'{2,}")
SAMPLES = 40


class Recipe:
    """An edition's rules, compiled."""

    def __init__(self, d):
        self.d = d
        self.script = re.compile(d.get("script") or r"\w")
        self.redirect = re.compile(d["redirect"], re.I)
        self.lang = [re.compile(x) for x in d["lang"]]
        self.lang_line = re.compile(d["lang_line"]) if d.get("lang_line") else None
        self.pos = [(re.compile(p[0]), p[1], p[2] if len(p) > 2 else "", p[3] if len(p) > 3 else "")
                    for p in d.get("pos") or ()]
        self.sections = [(re.compile(p[0]), p[1]) for p in d.get("sections") or ()]
        self.exclude = re.compile(d["exclude_categories"]) if d.get("exclude_categories") else None
        self.keep = re.compile(d["keep_categories"]) if d.get("keep_categories") else None
        self.hint = re.compile(d["hint"]) if d.get("hint") else None
        self.marks = re.compile(d.get("sound_marks") or r"(?!x)x")
        self.field = re.compile(d["field"]) if d.get("field") else None
        self.label = re.compile(d["label"]) if d.get("label") else None
        self.labels = set(d.get("labels") or ())
        self.figurative = re.compile(d["figurative"]) if d.get("figurative") else None
        self.fig_label = d.get("figurative_label") or ""
        self.idiom_split = [re.compile(x) for x in d.get("idiom_split") or ()]
        self.idiom_max = int(d.get("idiom_max_words") or 8)
        self.comma_max = int(d.get("comma_split_max_words") or 0)
        # A LINE OF AN EXAMPLES SECTION THE PAGE'S OWN FORM DECIDES (fa): `headword_sign` (~) stands for the
        # headword; `quotation` {"verse", "example_prefix", "ref"} -- a verse of two halves or a line that says it is
        # an example, the poet or book in brackets its reference; `synonym_list_max_words` -- short words between
        # commas ("میل، رغبت.") are a definition by synonyms
        self.head_sign = d.get("headword_sign") or ""
        # A SENSE LINE THAT SAYS IT IS SOMETHING ELSE (turn 3): `not_a_sense`, its first words (fa: ریشه‌شناسی,
        # "etymology": an essay the page wrote as a numbered line)
        self.not_a_sense = re.compile(d["not_a_sense"]) if d.get("not_a_sense") else None
        # A GLOSS AS THE PRINTED DICTIONARY LEFT IT (turn 5): `gloss_strip`, its marks taken out of every gloss
        # (hi: "^६", "†", a leading "वि"); `gloss_drop`, what is then no sense at all (hi: "पुं ।", the gender alone)
        self.gloss_strip = re.compile(d["gloss_strip"]) if d.get("gloss_strip") else None
        self.gloss_drop = re.compile(d["gloss_drop"]) if d.get("gloss_drop") else None
        q = d.get("quotation") or {}
        self.verse = re.compile(q["verse"]) if q.get("verse") else None
        self.example_prefix = re.compile(q["example_prefix"]) if q.get("example_prefix") else None
        self.quote_ref = re.compile(q["ref"]) if q.get("ref") else None
        self.syn_list_max = int(d.get("synonym_list_max_words") or 0)
        self.light = list(d.get("light_verbs") or ())
        self.joined_min = int(d.get("joined_light_verb_min") or 3)
        self.seps = re.compile(d.get("list_seps") or r"[,;]")
        self.etym_defs = bool(d.get("etym_definitions"))
        self.synonym_lines = bool(d.get("synonym_lines"))
        self.bold_headword_related = bool(d.get("bold_headword_related"))
        # AN EDITION THAT WRITES A DEFINITION AS PROSE (ar: "كم هو اسم استفهام ..."): on a page of the language
        # with no numbered definition, the first sentence of its first line of text is the sense, labelled PROSE
        self.prose_defs = bool(d.get("prose_definitions"))
        self.prose_not = re.compile(d["prose_not_a_sense"]) if d.get("prose_not_a_sense") else None
        self.pos_icon = re.compile(d["pos_icon"], re.I) if d.get("pos_icon") else None
        self.abbr = re.compile(d["abbreviation"]) if d.get("abbreviation") else None
        self.abbrs = dict(d.get("abbreviations") or {})
        # templates the edition writes inside a line, read BEFORE the line is cleaned (plain() drops templates)
        self.templates = {_name_key(k): ({"text": v} if isinstance(v, str) else dict(v))
                          for k, v in (d.get("templates") or {}).items()}
        for k in d.get("label_templates") or ():         # {{قدیم}}: the label is the template's own name
            self.templates.setdefault(_name_key(k), {"label": k})
        self.template_patterns = [(re.compile(k), dict(v)) for k, v in d.get("template_patterns") or ()]
        self.templates_out = re.compile(d["templates_out"], re.I) if d.get("templates_out") else None
        self.code = (d.get("edition") or "").replace("wiktionary", "")
        # the words a missing word cannot stand beside: `and` joins two of a kind, `words` need what follows them
        c = d.get("connectives") or {}
        ands = "|".join(re.escape(x) for x in c.get("and") or ())
        self.and_hole = re.compile(r"\s+(?:%s)\s*%s|%s\s*(?:%s)\s+" % (ands, HOLE, HOLE, ands)) if ands else None
        self.connectives = set(c.get("and") or ()) | set(c.get("words") or ())
        self.headword_line = re.compile(d["headword_line"]) if d.get("headword_line") else None
        self.title_is_headword = bool(d.get("title_is_headword"))
        self.title_sound = bool(d.get("vowelled_title_is_sound"))
        self.sound_templates = list(d.get("sound_templates") or ())
        self.headword_in_script = bool(d.get("headword_in_script"))
        self.section_templates = dict(d.get("section_templates") or {})
        # the labels that open the English line of a translations section ({{انگلیسی}}: ...), as plain words
        self.english_labels = {x.casefold() for x in d.get("unsorted_english_labels") or ()}
        self.idiom_bullets = bool(d.get("idiom_bullets"))
        self.idiom_needs_head = d.get("idiom_needs_head", True)
        self.see_also = re.compile(d["see_also"]) if d.get("see_also") else None
        self.dict_lines = DictLines(d["dictionary_lines"]) if d.get("dictionary_lines") else None
        self.gov = re.compile(d["gov"]) if d.get("gov") else None
        self.page_forms = list(d.get("page_forms") or ())
        self.lemma_keys = list(d.get("lemma_keys") or ())

    def abbreviation(self, line):
        """(pos, label) of a line that is only an abbreviated part of speech, or None."""
        m = self.abbr.match(line) if self.abbr is not None else None
        if not m:
            return None
        k = re.sub(r"\s+", " ", m.group(1).rstrip(".").strip())
        got = self.abbrs.get(k) or self.abbrs.get(k.split(" ")[0])
        if not got:
            return None
        return ("", got[6:]) if got.startswith("label:") else (got, "")

    def heading(self, text):
        """('lang' | 'pos' | a section's kind | '', pos, kind, label) of a heading's cleaned text."""
        if self.d.get("heading_without_marks"):
            text = self.marks.sub("", text).replace("ٱ", "ا")
        for r in self.lang:
            if r.search(text):
                return "lang", "", "", ""
        for r, pos, kind, label in self.pos:
            if r.search(text):
                return ("skip", "", "", "") if pos == "skip" else ("pos", pos, kind, label)
        for r, kind in self.sections:
            if r.search(text):
                return kind, "", "", ""
        return "", "", "", ""


def load_recipe(name):
    path = name if os.path.isabs(name) else os.path.join(HERE, "lang", name)
    with open(path, encoding="utf-8") as f:
        return Recipe(json.load(f))


# ---------------------------------------------------------------- wikitext to plain text

def plain(text):
    """A line of wikitext as plain text: links by their words, templates, references, files and markup out."""
    t = _REF.sub("", text or "")
    t = _FILE.sub("", t)
    for _ in range(3):
        t2 = _TEMPLATE.sub("", t)
        if t2 == t:
            break
        t = t2
    t = _LINK.sub(lambda m: m.group(2), t)
    t = _EXTLINK.sub(lambda m: m.group(1), t)
    t = _TAG.sub("", t)
    t = _QUOTES.sub("", t)
    t = t.replace("&nbsp;", " ").replace("\u200f", "").replace("\u200e", "")
    t = re.sub(r"\s+", " ", t).strip()
    return t.strip(" ;؛")


# ---------------------------------------------------------------- templates

HOLE = "\ue000"           # where a template nobody knows stood, while its line is read
_LANG_CODE = re.compile(r"[a-z]{2,3}(?:-[A-Za-z-]+)?")
_LINKED = {"link": True}
_LABEL = {"labels_from": 1, "lang": True}
_ASIDE = {"aside": "({*})"}
_OUT = {"text": ""}
_QUOTE = {"text": "{passage|text|1}", "ref": "{ref|author}[, {title}][, {year}{date}]", "trans": "{t|translation|2}",
          "lang": True}
# THE NAMES EVERY EDITION HAS: borrowed from the English Wiktionary with their arguments ({{l|LANGUAGE|word|shown}}).
# A recipe's own rule for a name comes first (Persian's {{m}} is also its mark of the masculine: no argument, no word).
COMMON = {
    "l": _LINKED, "link": _LINKED, "ll": _LINKED, "m": _LINKED, "mention": _LINKED, "lang": _LINKED,
    "w": {"text": "{2|1}"}, "wikipedia": _OUT, "pagename": {"text": "{PAGENAME}"},
    "lb": _LABEL, "lbl": _LABEL, "label": _LABEL, "sense": {"labels_from": 1, "aside": ""},
    "q": _ASIDE, "qual": _ASIDE, "qualifier": _ASIDE, "gloss": {"text": "({1})", "aside": None},
    "n-g": {"text": "{1}"}, "non-gloss": {"text": "{1}"}, "non-gloss definition": {"text": "{1}"},
    "ux": _QUOTE, "uxi": _QUOTE, "uxa": _QUOTE, "usex": _QUOTE, "quote": _QUOTE, "quote-book": _QUOTE,
    "quote-web": _QUOTE, "quote-journal": _QUOTE, "quote-song": _QUOTE, "quote-text": _QUOTE,
    "syn": {"list": "syn", "lang": True}, "synonyms": {"list": "syn", "lang": True},
    "ant": {"list": "ant", "lang": True}, "antonyms": {"list": "ant", "lang": True},
    "plural of": {"form": ["plural"], "lang": True}, "alt form": {"form": ["spelling"], "lang": True},
    "alternative form of": {"form": ["spelling"], "lang": True},
    "alternative spelling of": {"form": ["spelling"], "lang": True},
    "present participle of": {"form": ["participle", "present"], "lang": True},
    "g": _OUT, "f": _OUT, "n": _OUT, "c": _OUT, "p": _OUT, "nbsp": {"text": " "}, "•": {"text": "،"},
}
_COMMON_OUT = re.compile(r"(?:cite|ref|webarchive|isbn|issn|citation|rfv?|rfd|c?wikipedia)(?:[ -].*)?$")
# a translation: a word of another language, no word of a definition, no related word
# where a word comes from: a sentence of its own ("from Middle Persian ..."), whose words these do not hold
_ORIGIN = re.compile(r"(?:inh|der|bor|cog|noncog|ncog|etyl|uder|lbor|inherited|derived|borrowed|cognate)\+?$")
_TRANSLATION = re.compile(r"(?:ت[0+]?|tt?[+-]?|t-simple|trad)$")


def _name_key(name):
    return re.sub(r"[\s_]+", " ", name).strip().casefold()


def template_rule(name, pos, rx):
    """The rule for a template by its name: the recipe's, a pattern of it, what is no text at all, COMMON; or None."""
    k = _name_key(name)
    if k in rx.templates:
        return rx.templates[k]
    if _ORIGIN.match(k):
        return None
    for r, rule in rx.template_patterns:
        if r.match(k):
            return rule
    if rx.templates_out is not None and rx.templates_out.match(k) or _COMMON_OUT.match(k) or _TRANSLATION.match(k):
        return _OUT
    if _LANG_CODE.fullmatch(k) and k not in COMMON:
        return _OUT                                       # {{en}}: a language's name, over a translation
    return COMMON.get(k)


def _filled(fmt, vals, title):
    """A rule's words with a template's arguments put in: {1}, {ref}; {2|1} the first that is written; {*} all of
    them; [a part in square brackets] only where every argument it names is written."""
    def arg(m):
        for k in m.group(1).split("|"):
            v = title if k == "PAGENAME" else ", ".join(vals["*"]) if k == "*" else vals.get(k)
            if v:
                return v
        return ""
    ref = re.compile(r"\{([^{}]+)\}")
    out = re.sub(r"\[([^\[\]]*)\]",
                 lambda m: ref.sub(arg, m.group(1)) if all(arg(x) for x in ref.finditer(m.group(1))) else "", fmt)
    return ref.sub(arg, out)


def mend(t, rx):
    """A line that had a template, as a reader may be shown it.  What a template left behind is tidied: an empty
    parenthesis, a separator with nothing between it and the next.  A HOLE (a template nobody knows) is gone without
    a trace at the head of a sentence (there it is a label), at its end (a note), alone between two separators, and
    with the "and" that joined it to its neighbour; elsewhere a word of the sentence is missing, which word nobody
    can say, and THAT SENTENCE IS LEFT OUT with what follows it -- the whole line where it is the first.  No word is ever put in."""
    if HOLE in t:
        if rx.and_hole is not None:
            for _ in range(4):
                t = rx.and_hole.sub(" ", t)
        left = []
        for s in re.split(r"(?<=[.!?؟।])\s+", t):
            whole = s
            for m in re.finditer(HOLE, whole):
                before, after = whole[:m.start()].rstrip(HOLE + " "), whole[m.end():].lstrip(HOLE + " ")
                last = (re.findall(r"[^\s(«،,؛;]+$", before) or [""])[0]
                at_start = not before or before[-1] in "(«[،,؛;:"
                at_end = not after or after[0] in ".،,؛;:)»]!?؟।"
                glued = whole[m.end():m.end() + 1] == "\u200c"
                if last.casefold() in rx.connectives or glued or not (at_start or (at_end and not re.search(
                        r"\w", after))):
                    s = None
                    break
            if s is None:
                break                             # what follows leans on what is gone ("this term ..." of an etymology)
            if re.search(r"\w", s.replace(HOLE, "")):
                left.append(s)
        t = " ".join(left).replace(HOLE, "")
    for _ in range(3):
        t = re.sub(r"\(\s*[،,؛;:.]*\s*\)|\[\s*\]|«\s*»|“\s*”", "", t)
        t = re.sub(r"\s+([،,؛;:]|\.(?!\.))", r"\1", t)
        t = re.sub(r"([،,؛;:])(?:\s*[،,؛;:])+", r"\1", t)
        t = re.sub(r"[،,؛;:]\s*(?=\.(?!\.))", "", t)
        t = re.sub(r"(?<!\.)\.\s*\.(?!\.)", ".", t)
        t = re.sub(r"^[\s،,؛;:]+|^\.(?!\.)\s*", "", t)
    t = re.sub(r"\(\s+", "(", re.sub(r"\s+\)", ")", re.sub(r"\s+", " ", t)))
    return t.strip(" ;؛")


def heading_text(text):
    t = _FILE.sub("", text or "")
    t = _TAG.sub("", t)                                  # <big>اسم</big>: the markup is not the heading's text
    t = _LINK.sub(lambda m: m.group(2), t)
    return re.sub(r"\s+", " ", t.replace("'''", "")).strip(" :=")


# ---------------------------------------------------------------- one page

class Page:
    """What the engine made of one page: entries, and an outcome."""

    def __init__(self):
        self.entries = []
        self.outcome = ""
        self.forms = []
        self.keys = []
        self.lines_read = {}           # examples-section lines read by their form: {"quotations", "senses"}
        self.unsorted = []             # UNSORTED: the translations sections' English words, in their order


def _skeleton(s, rx):
    return rx.marks.sub("", s).replace(" ", "").replace("\u200c", "").replace("/", "").replace("ـ", "")


def _sound_line(line, rx):
    """The first pronunciation of a pronunciation line, slashes kept, or ""."""
    line = _FILE.sub("", line)
    m = re.search(r"/(.+)/", line)
    if not m:
        m = re.search(r"\[([^\[\]]+?)\]", line)
        if not m:
            return ""
    first = re.split(r"/?\s*-{2,}\s*/?|،|\s+یا\s+", m.group(1))[0].strip("/ ")
    first = plain(first)
    return first if first and rx.script.search(first) else ""


def _sound(first, word, rx):
    """(sound, hint) of a pronunciation as written: a sound only where its letters are the headword's, words put
    back where the headword has spaces; a hint otherwise."""
    if not first:
        return "", ""
    joined = first.replace("/", "")
    if _skeleton(joined, rx) != _skeleton(word, rx):
        return "", first
    # put back the headword's spaces and joiners, by its letters
    out, i = [], 0
    letters = [ch for ch in joined if ch not in " \u200c"]
    for ch in word:
        if ch in " \u200c":
            out.append(ch)
            continue
        # copy the letter and the marks after it
        while i < len(letters) and rx.marks.match(letters[i]):
            out.append(letters[i])
            i += 1
        if i < len(letters):
            out.append(letters[i])
            i += 1
        while i < len(letters) and rx.marks.match(letters[i]):
            out.append(letters[i])
            i += 1
    out.extend(letters[i:])
    return "".join(out), ""


def _kind(word, pos, given, rx):
    if given:
        return given if given != "phrase" or len(word.split()) > 1 or "\u200c" in word else "word"
    ws = word.split()
    if len(ws) > 1:
        # a light verb with the word it carries (پافشاری کردن, دست زدن); a longer run ending in one is a phrase
        return "compound-verb" if ws[-1] in rx.light and len(ws) <= 3 else "phrase"
    if pos == "verb":
        for lv in rx.light:
            if word.endswith("\u200c" + lv):
                return "compound-verb"
            if word.endswith(lv) and len(word) - len(lv) >= rx.joined_min:
                return "compound-verb"
    return "word"


def _compound_of(word, title, rx):
    """Is `word` the page's word with a light verb (قال گذاشتن, چک‌دادن on the page قال, چک)?"""
    if not rx.light or not title or " " in title.strip():
        return False
    w = (word or "").strip()
    if not w.startswith(title):
        return False
    rest = w[len(title):]
    return bool(rest) and rest[0] in " \u200c" and rest[1:].strip() in rx.light


# a line of a part-of-speech section that is a compound verb with its meaning: "#قال گذاشتن: ...", "چک‌دادن: ...",
# "#[[شیر کردن]] ..." -- the light verb's word is the page's word, the meaning follows a colon or the link
_CV_LINE = re.compile(r"^[#*]*\s*(?:\[\[([^\]|]+)(?:\|[^\]]*)?\]\]\s*[:：]?|([^:：\[\]]{2,40}?)\s*[:：])\s*(.+)$")


def _cv_line(s, title, rx):
    m = _CV_LINE.match(s)
    if not m:
        return None
    word = plain(m.group(1) or m.group(2) or "").strip(" '")
    meaning = plain(m.group(3)).strip()
    if not _compound_of(word, title, rx) or len(re.sub(r"[\W_]+", "", meaning)) < 2:
        return None
    return word, meaning


def _items(t, rx):
    t = re.sub(r"\s*\([^()]*\)\s*\.?\s*$", "", t)                # (للمعنى الأول): which sense, not a word
    return [w.strip(" .") for w in rx.seps.split(t) if w.strip(" .") and len(w.split()) <= 5]


def _words_of(line, rx, title=""):
    """The words of a line of a list of synonyms, antonyms, derived or related words."""
    if "{{" not in line:
        return _items(plain(line.lstrip("*#: ")), rx)
    if _is_translation(line, rx):
        return []
    defined = _DEFINED.match(line)
    lead = None if defined else _LEAD.match(line)
    if lead:                                      # "Castellers: {{e-propi|ca|baix}}, ...": what the list is of
        line = line[lead.end():]
    raw = templates_of(defined.group(1), rx, title, listed=True)[0] if defined else ""
    if not re.search(r"\w", raw):                  # {{q|errada}}: [[cagada l'hemus]], ...: a remark, then the words
        raw = templates_of(line.lstrip("*#: "), rx, title, listed=True)[0]
    out = [re.sub(r"\s*\([^()]*\)\s*$", "", w).strip(" .:") for w in _items(plain(raw), rx)]
    return [w for w in out if w and HOLE not in w and w != title]


_ONLY_A_PLACE = re.compile(r"\W*\([^()]*\d\s*\)\W*")            # (الأعراف: 57)
# "* {{l|fa|سلام کردن}}: (مصدر لازم) ...", a bold word and the root it comes from: the word, then what is said of it
_DEFINED = re.compile(r"[*#:]+\s*(\{\{[^{}|]+\|[^{}]*\}\}(?=\s*:)|\'\'\'[^\']+\'\'\'(?=\s*:?\s*[^\s،,؛;:]))\s*:?\s*(.*)$")
_LEAD = re.compile(r"[*#:]+\s*[^:،,؛;{}\[\]]{1,40}:\s*(?=\{\{|\[\[)")


def _is_translation(line, rx):
    """A bullet of a list that is a translation the page put there: it opens with a language's name as a template
    ({{en}}: ..., *{{انگلیسی}}: [[west]]), or its words are translation templates."""
    names = [_name_key(m.group(1).split("|")[0]) for m in _INNER.finditer(line)]
    first = re.match(r"[*#:;\s\']*\{\{([^{}|]*)", line)
    if first:
        k = _name_key(first.group(1))
        rule = rx.templates.get(k)
        if (rule or {}).get("language") or rule is None and k not in COMMON and _LANG_CODE.fullmatch(k):
            return True
    return any(_TRANSLATION.match(n) and n not in rx.templates for n in names)


class _Entry:
    def __init__(self, word, pos="", kind="", labels=(), page=""):
        self.word, self.pos, self.kind_given = word, pos, kind
        self.labels = list(labels)
        self.page = page
        self.said, self.hint = "", ""
        self.senses, self.related = [], []

    def out(self, rx):
        sound, hint = _sound(self.said, self.word, rx)
        if not sound and rx.title_sound and rx.marks.search(self.word):
            sound = self.word
        return {"word": self.word, "pos": self.pos, "kind": _kind(self.word, self.pos, self.kind_given, rx),
                "sound": sound, "hint": self.hint or hint, "labels": self.labels, "page": self.page,
                "senses": self.senses, "related": self.related, "lemma_only": getattr(self, "lemma_only", False)}


def _label_of(gloss, rx):
    labels = []
    while True:
        m = rx.label.match(gloss) if rx.label else None
        if not m:
            break
        lab = m.group(1).strip()
        has_colon = gloss[m.start():m.end()].rstrip().endswith((":", "："))
        if len(lab.split()) <= 4 and (has_colon or lab in rx.labels):
            labels.append(lab)
            gloss = gloss[m.end():].strip()
        else:
            break
    if rx.figurative:
        m = rx.figurative.match(gloss)
        if m:
            labels.append(rx.fig_label)
            gloss = gloss[m.end():].strip()
    return gloss, labels


_SAME_LETTER = str.maketrans({"ي": "ی", "ك": "ک", "ؤ": "و", "أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه"})


def _spelling_of(hw, title, rx):
    """M39: is the bold line `hw` a spelling of the page's word `title` (letters only, the Arabic letters as the
    Persian): the one holds the other, or they share at least 45% of their letters in order (difflib's ratio):
    آموختن on آمختن, آکادمی on آدکامی and a misspelt title alike; «می ایستد» on آوردن, فیزیک on شم are not."""
    import difflib
    a = re.sub(r"\W", "", _bare(hw, rx)).translate(_SAME_LETTER)
    b = re.sub(r"\W", "", _bare(title, rx)).translate(_SAME_LETTER)
    return bool(a and b and (a in b or b in a or difflib.SequenceMatcher(None, a, b).ratio() >= 0.45))


def _fold(s):
    return re.sub(r"[\s\u200c\u064b-\u0652]", "", s)


def _example_line(text, rx):
    """What an examples-section line with no idiom marker is, where its own form says: ("quotations", {"text",
    "ref"}) -- a verse of two halves of like length, or a line that says it is an example; ("senses", [synonyms]) --
    short words between commas; or None."""
    t = text.strip()
    if rx.syn_list_max and "،" in t and not re.search(r"[:;()؛]", t):
        parts = [p for p in re.split(r"\s*،\s*", t.strip(" .")) if p]
        if len(parts) > 1 and all(len(p.split()) <= rx.syn_list_max for p in parts):
            return "senses", parts
    ref = ""
    body = t
    if rx.quote_ref:
        m = rx.quote_ref.search(t)
        if m:
            ref, body = m.group(1).strip(), t[:m.start()].strip()
    if rx.example_prefix and rx.example_prefix.match(body):
        return "quotations", {"text": rx.example_prefix.sub("", body).strip(), "ref": ref}
    if rx.verse:
        m = rx.verse.match(body)
        if m:
            a, b = [x.strip() for x in re.split(r"\s*-{2,}\s*", body, maxsplit=1)]
            if a and b and 0.5 <= len(a) / len(b) <= 2 and len(a.split()) <= 15 and len(b.split()) <= 15:
                return "quotations", {"text": "%s / %s" % (a, b.rstrip(" .")), "ref": ref}
    return None


def _idiom(text, head, rx):
    """(idiom, meaning, figurative) of an examples-section line, or None."""
    for n, r in enumerate(rx.idiom_split):
        m = r.search(text)
        if not m:
            continue
        left, right = text[:m.start()].strip(" .،:："), text[m.end():].strip()
        if left and right and len(left.split()) <= rx.idiom_max and left != head and \
                (not rx.idiom_needs_head or _fold(head) in _fold(left)):
            return left, right, n == 0
        return None
    if rx.comma_max:
        left, sep, right = text.partition("،")
        left, right = left.strip(), right.strip(" .")
        if sep and right and len(left.split()) <= rx.comma_max and _fold(head) in _fold(left) and left != head:
            return left, right, False
    return None


_INNER = re.compile(r"\{\{([^{}]*)\}\}")


def targs(inner):
    """(name, [positional], {named}) of a template's inside, "تكسير|خَاطِر" -> ("تكسير", ["خَاطِر"], {}); the bar of a
    link ([[دعوی|دَعْوی]]) parts no arguments."""
    bits = re.split(r"\|(?![^\[\]]*\]\])", inner)
    pos, named = [], {}
    for b in bits[1:]:
        k, eq, v = b.partition("=")
        if eq and re.match(r"^[^\s\[\]'\".]{1,20}$", k.strip()):
            named[k.strip()] = plain(v)
        else:
            pos.append(plain(b))
    for k in sorted(k for k in named if k.isdigit() and k.isascii()):
        n = int(k)                                       # {{l|fa|2=درود}}
        if 0 < n <= 9:
            pos.extend([""] * (n - len(pos)))
            pos[n - 1] = pos[n - 1] or named[k]
    return bits[0].strip(), pos, named


_PARAM = re.compile(r"\{\{\{[^{}|]*(?:\|([^{}]*))?\}\}\}")


def templates_of(line, rx, title="", listed=False):
    """A line's templates, read and put in words: -> (line, {"labels", "forms", "pos", "see", "lists", "examples",
    "ref", "trans", "unknown"}).  `listed`: a line of a list of words, where only words are wanted.

    A rule's keys: "text" (or the rule itself, a string) what is written in its place (_filled says how); "bare" the
    same where it has no argument, "by_args" {how many it has: the same}; "link": true the word linked, {{l|LANGUAGE|word|shown}}; "label" the sense gains
    it; "labels_from" its arguments from that one on are labels; "aside" at the head of a definition a label, else
    these words, in a list nothing; "form" [tags] the page's word is a form of argument "arg" (1); "pos"; "see" a
    related word, argument "arg"; "list" syn or ant: its arguments; "example" an example of the sense; "ref" and
    "trans" those of the example it is; "map" {argument: {written: read}}; "lang" its first argument may be a
    language's code, not counted; "language" it is a language's name."""
    got = {"labels": [], "forms": [], "pos": "", "see": [], "lists": [], "examples": [], "ref": "", "trans": "",
           "unknown": []}
    if "{{" not in line:
        return line, got
    line = _FILE.sub("", _REF.sub("", line))             # a reference's own templates are the reference's
    for _ in range(3):
        line = _PARAM.sub(lambda m: m.group(1) or "", line)     # {{{name|what stands in its place}}}

    def one(m):
        name, pos, named = targs(m.group(1))
        rule = template_rule(name, pos, rx)
        if rule is None:
            got["unknown"].append(name)
            return HOLE
        code = ""
        if (rule.get("lang") or rule.get("link")) and pos and _LANG_CODE.fullmatch(pos[0]) and \
                (len(pos) > 1 or rule.get("lang") and named):
            code, pos = pos[0], pos[1:]
        for k, table in (rule.get("map") or {}).items():
            n = int(k) - 1
            if len(pos) > n:
                pos[n] = table.get(pos[n], table.get("", pos[n]))
        vals = dict(named, **{str(i): a for i, a in enumerate(pos, 1)})
        vals["*"] = [x for x in pos if x]
        vals["label"] = rule.get("label") or ""
        fill = lambda k: _filled(rule.get(k) or "", vals, title)      # noqa: E731
        n = int(rule.get("arg") or 1)                    # which argument names the word ({{forma-p|ca|X}}: 2)
        arg = pos[n - 1] if len(pos) >= n else ""
        at_head = not got["forms"] and not re.search(r"\w", _TEMPLATE.sub("", line_now[:m.start()]).replace(HOLE, ""))
        if rule.get("link"):
            if listed and code and rx.code and code != rx.code:
                return ""                                # a word of another language, in a list of this one's
            word = (pos[1] if len(pos) > 1 else "") or named.get("alt") or (pos[0] if pos else "")
            said = named.get("t") or named.get("gloss") or (pos[2] if len(pos) > 2 else "")
            return "%s (%s)" % (word, said) if word and said and not listed else word
        if rule.get("label"):
            got["labels"].append(fill("label"))
        if rule.get("labels_from") and not listed:
            # {{marca|ca|anatomia|esport}}: the labels are the arguments from the n-th on
            got["labels"].extend(x for x in pos[int(rule["labels_from"]) - 1:] if x and x != "_")
        if rule.get("form") and arg:
            got["forms"].append((arg, [_filled(x, vals, title) for x in rule["form"]]))
        if rule.get("pos"):
            got["pos"] = got["pos"] or rule["pos"]
        if rule.get("see") and arg:
            got["see"].append((rule["see"], arg))
        if rule.get("list"):
            got["lists"].extend((rule["list"], x) for x in pos if x)
        if rule.get("example") and fill("example"):
            got["examples"].append(fill("example"))
        # "Ara Llibres, 2015, {{ISBN|...}}.": no comma left where the number stood
        got["ref"] = got["ref"] or re.sub(r"[\s,،;؛:]+\.?$", "", fill("ref")).strip()
        got["trans"] = got["trans"] or fill("trans")
        if "aside" in rule:
            if listed:
                return ""
            if rule["aside"]:
                if at_head:
                    got["labels"].extend(vals["*"])
                    return ""
                return fill("aside") if vals["*"] else ""
        fmt = (rule.get("by_args") or {}).get(str(len(vals["*"])))
        text = _filled(fmt, vals, title) if fmt is not None else fill("bare") if "bare" in rule and not vals["*"] else "" if rule.get("form") and arg else fill("text")
        return text.replace("\\\\", " / ")
    for _ in range(5):
        line_now = line
        line = _INNER.sub(one, line)
        if line == line_now:
            break
    return line, got


def read_line(line, rx, title=""):
    """A line of wikitext as a reader is shown it, and what its templates said: plain() where it has no template."""
    if "{{" not in line:
        return plain(line), templates_of("", rx)[1]
    raw, got = templates_of(line, rx, title)
    got["labels"] = [x for i, x in enumerate(got["labels"]) if x and x not in got["labels"][:i]]
    return mend(plain(raw), rx), got


def _keys(text, rules):
    """The (root|pattern) keys of a page's templates named by `rules` ([{"template", "root", "pattern"}])."""
    out = []
    for m in _INNER.finditer(text):
        name, pos, named = targs(m.group(1))
        for r in rules:
            if name == r["template"] and named.get(r["root"]) and named.get(r["pattern"]):
                out.append(re.sub(r"\s+", "", named[r["root"]]) + "|" + re.sub(r"\s+", " ", named[r["pattern"]]))
    return out


class DictLines:
    """The rules of an old printed dictionary pasted in a line per word (the Hindi Shabdsagar):
       HEADWORD [^n] POS [etymology] <br><br>१. sense । synonym । उ॰—quotation ।—source । मुहा॰—IDIOM = meaning ।
    from the recipe's `dictionary_lines`."""

    def __init__(self, d):
        self.pos = [(re.compile(p[0]), p[1], list(p[2]) if len(p) > 2 else []) for p in d["pos"]]
        alt = "|".join("(?:%s)" % p[0] for p in d["pos"])
        # a line may open with its first sense number before the headword (१. गायक संज्ञा ...): not the word's
        self.head = re.compile(r"^\s*(?:[०-९0-9]{1,2}\s*\.\s+)?(?:''')?(?P<w>[^\[\]<>=]{1,60}?)(?:''')?\s*(?:\^\s*[०-९0-9]+)?\s*[†*‡]*\s*"
                               r"(?P<pos>%s)" % alt)
        self.number = re.compile(d["sense_number"])
        self.markers = {k: re.compile(v) for k, v in d["markers"].items()}
        self.split = re.compile("(" + "|".join(d["markers"].values()) + ")")
        self.see = re.compile(d["see"]) if d.get("see") else None
        self.drop = re.compile(d["drop"]) if d.get("drop") else None
        self.stop = d.get("stop") or "।"
        self.notes = tuple(d.get("notes") or ("#", "*"))
        self.mark = re.compile(d["headword_mark"]) if d.get("headword_mark") else None

    def match(self, line):
        """The head of a line that starts an entry (a headword of at most four words, then its part of speech)."""
        m = self.head.match(line)
        if m and len(m.group("w").split()) <= 4 and self.stop not in m.group("w"):
            return m
        return None


def _clean_dl(t, dl):
    t = plain(t.replace("<br>", " "))
    if dl.drop is not None:
        t = dl.drop.sub("", t)
    return re.sub(r"\s+", " ", t).strip(" ।—-,;")


def _dict_line(line, rx, dl, page):
    """One pasted dictionary line -> ([entry], [(word, target)] redirects), or None where it is not one."""
    m = dl.match(line)
    if not m:
        return None
    word = plain(m.group("w")).strip(" ,")
    pos, labels = "", []
    for r, p_, labs in dl.pos:
        if r.fullmatch(m.group("pos").strip()):
            pos, labels = p_, list(labs)
            break
    if dl.mark is not None:
        mk = dl.mark.search(word)
        if mk:
            # the dictionary's mark of an old or poetic word (परेवा पु): a label, not part of the word
            labels.append(mk.group(1))
            word = word[:mk.start()].strip()
    if not word or not rx.script.search(word):
        return None
    rest = line[m.end():]
    rest = re.sub(r"^\s*(?:\[[^\[\]]*\]\s*)+", "", rest)              # the etymology, the forms: [सं॰ वधिर]
    pieces = [x for x in dl.number.split(rest)]
    senses, idioms, related, redirects = [], [], [], []
    for piece in pieces:
        bits = dl.split.split(piece)
        gloss, examples = _clean_dl(bits[0], dl), []
        for i in range(1, len(bits) - 1, 2):
            mark = next(k for k, r in dl.markers.items() if r.fullmatch(bits[i]))
            text = bits[i + 1]
            if mark == "quote":
                q = re.match(r"(.*?)\s*।?\s*—\s*([^।]{0,80}?)\s*।\s*(.*)$", text, re.S)
                t, ref = (q.group(1), q.group(2)) if q else (text, "")
                t = _clean_dl(t, dl)
                if t:
                    examples.append({"text": t + " ।", "ref": _clean_dl(ref, dl)})
            elif mark == "such_as":
                t, _sep, after = text.partition(dl.stop)
                t = _clean_dl(t, dl)
                if t:
                    examples.append({"text": t + " ।", "ref": ""})
                if not gloss:
                    gloss = _clean_dl(after, dl)
            elif mark == "idioms":
                cur = None
                for tok in text.split(dl.stop):
                    if "=" in tok:
                        left, _e, right = tok.partition("=")
                        left = _clean_dl(left, dl)
                        names = [x.strip() for x in re.split(r"\s*,?\s+या\s+|\s*,\s*", left) if x.strip()]
                        # गश्त मारना या लगाना: a one-word alternative replaces the first one's last word
                        names = [n if n is names[0] or len(n.split()) > 1 or len(names[0].split()) < 2
                                 else " ".join(names[0].split()[:-1] + [n]) for n in names]
                        cur = {"names": names, "gloss": [_clean_dl(right, dl)]}
                        idioms.append(cur)
                    elif cur is not None and _clean_dl(tok, dl):
                        cur["gloss"].append(_clean_dl(tok, dl))
            elif mark == "light":
                for v in re.split(r"\s*।\s*—?\s*|\s*,\s*", plain(text)):
                    v = v.strip(" —-")
                    if v and len(v.split()) <= 2 and rx.script.search(v):
                        related.append(("compound-verb", word + " " + v))
            elif mark == "compounds":
                for v in re.split(r"\s*[।,]\s*", plain(text)):
                    v = v.strip(" —-")
                    if v and len(v.split()) <= 4 and rx.script.search(v):
                        related.append(("derived", v))
        if dl.see is not None:
            sm = dl.see.match(gloss)
            if sm:
                related.append(("see", sm.group(1).strip()))
                if len(pieces) == 1 and not examples:
                    redirects.append((word, sm.group(1).strip()))
                    continue
        if gloss and re.fullmatch(r"(?:\S+॰\s*[,।]?\s*){1,3}", gloss):
            gloss = ""                   # फ़ा॰: an etymology the brackets did not hold, not a sense
        if gloss:
            senses.append({"gloss": gloss.rstrip(" ।") + " ।", "labels": [], "examples": examples})
    out = []
    head = {"word": word, "pos": pos, "kind": _kind(word, pos, "", rx), "sound": "", "hint": "", "labels": labels, "page": page,
            "senses": senses, "related": related}
    if senses:
        out.append(head)
    for idm in idioms:
        meaning = " । ".join(x for x in idm["gloss"] if x)
        for name in idm["names"]:
            if meaning and name != word and rx.script.search(name):
                out.append({"word": name, "pos": "", "kind": "idiom", "sound": "", "hint": "", "labels": [],
                            "page": page, "senses": [{"gloss": meaning + " ।", "labels": [], "examples": []}],
                            "related": []})
                head["related"].append(("idiom", name))
    for rel, w in related:
        if rel == "compound-verb":
            # the verbs the word is used with: a compound verb the dictionary names but does not define
            out.append({"word": w, "pos": "verb", "kind": "compound-verb", "sound": "", "hint": "", "labels": [],
                        "page": page, "senses": [], "related": [], "lemma_only": True})
    if not senses:
        out = [e for e in out if e is not head]
    return out, redirects


_T_EN = re.compile(r"\{\{\s*(?:ت|t\+?|trad|tt\+?)\s*\|\s*en\s*\|\s*([^|{}]+)[^{}]*\}\}")
_T_ANY = re.compile(r"\{\{\s*(?:ت|t\+?|trad|tt\+?)\s*\|\s*[a-z-]{2,8}\s*\|")
_ENGLISH = re.compile(r"[A-Za-z][A-Za-z'’ -]{0,40}")


def _unsorted_line(s, state, rx):
    """The English words of one line of a translations section: a line labelled English (;{{انگلیسی}}: [[through]]),
    the bare lines that go on with it (*[[abrogate]]), an English translation template anywhere ({{ت|en|hand}}).
    `state` remembers the language of the line before; another language's label, a definition or a template line
    ends it."""
    out = [m.group(1).strip() for m in _T_EN.finditer(s)]
    body = s.lstrip("*#;: ")
    if s.startswith("#") or (s.startswith("{{") and not _T_ANY.search(s)):
        state["lang"] = None                    # a definition, or the table's opening and closing templates
        return _english(out)
    label, colon, rest = body.partition(":")
    if colon and len(label) <= 40:              # a language's label: {{انگلیسی}}, {{fr}} in bold, [[آسی]], انگلیسی
        name = re.sub(r"[\[\]{}'*;]", " ", label).replace("|", " ").split()
        state["lang"] = "en" if any(x.casefold() in rx.english_labels for x in name) else "other"
        items = rest
    else:
        items = body                            # a bare line goes on with the language before it
    if state.get("lang") == "en" and not _T_ANY.search(items):
        links = [m.group(1).split("|")[0] for m in re.finditer(r"\[\[([^\[\]]*)\]\]", items)]
        out += links or re.split(r"[،,;؛]", plain(items))
    return _english(out)


def _english(words):
    return [w.strip() for w in words if w and _ENGLISH.fullmatch(w.strip()) and len(w.split()) <= 4]


def _bare(t, rx):
    return _fold(rx.marks.sub("", t or "").replace("ٱ", "ا")).casefold()


def _own_heading(text, title, rx):
    """A heading the recipe does not know, read as the page's own word: the word alone (with or without its vowels)
    -> ('title', ...); the word with its part of speech beside it ("فِقْه (اِسْمٌ)", "साँझ; संज्ञा; स्त्रीलिंग",
    "تعريف و معنى - ظَبْيٌ") -> what the rest is as a heading of the recipe; else ('', ...)."""
    w = _bare(title, rx)
    pieces = [x.strip() for x in re.split(r"[;؛,،()\[\]\-–—:]+", text or "") if x.strip()]
    if not w or not any(_bare(x, rx) == w for x in pieces):
        return "", "", "", ""
    for piece in pieces:
        if _bare(piece, rx) != w:
            got = rx.heading(piece)
            if got[0] == "pos":
                return got
    return ("title", "", "", "") if all(_bare(x, rx) == w for x in pieces) else ("", "", "", "")


PROSE = "prose"          # the label of a sense taken from a page's prose, not from a numbered definition line


def _prose_sentence(part, rx, title=""):
    """The first sentence of the first line of text in the language's part: not a heading, a list, a table, a
    template or a file; three words in the language's script or more."""
    for line in part:
        x = line.strip()
        if not x or _HEADING.match(x) or x[0] in "*#:;|{}!<" or x.startswith(("[[", "----", "__")):
            continue
        t = plain(x)
        if sum(1 for w in t.split() if rx.script.search(w)) < 3:
            continue
        first = re.split(r"(?<=[.!?؟।])\s+", t, maxsplit=1)[0].strip()
        # the headword line ("إيقَاع (اسم مفرد، جمعه إيقَاعَات)"), the word restated ("الحادثة .") and what the recipe
        # says is no sense (an etymology: "مشتقة من الجذر ...") define nothing: the next line is read
        rest = [w for w in re.sub(r"\([^()]*\)", " ", first).split()
                if rx.script.search(w) and _bare(w, rx) not in (_bare(title, rx), _bare("ال" + title, rx))]
        if len(rest) < 3 or (rx.prose_not is not None and rx.prose_not.search(first)):
            continue
        return first[:300]
    return ""


def _reads_as_text(body, rx):
    """A line in the language's script of three words of two letters or more once its marks are out (ثُ رَیْ یا,
    پَس پرَنَ, خَ جِ: the page word's syllables, not a definition)."""
    words = [x for x in re.split(r"[\s،,.؛;:()]+", rx.marks.sub("", body)) if x]
    return sum(1 for x in words if len(x) >= 2 and rx.script.search(x)) >= 3


_SYN_LINE = re.compile(r"\s*(?:\[\[[^\]]+\]\]\s*[،,؛]?\s*)+")


def parse_page(title, text, rx):
    """One page's wikitext -> Page.  outcome: redirect | not_language | excluded | no_definition | understood.

    A PAGE WITHOUT ITS OWN PART (M7, round one of the owner's order, 2026-12-25 evening).  Where the language's part
    gives no definition (or there is none), an edition may still hold the word's definitions outside it: Persian
    pages with Moin's lines pasted under the heading of the language the word came from (==عربی==, ==سنسکریت==)
    beside a Persian part that holds only the etymology, and pages with no language heading at all.  The recipe's
    `orphan` says when the whole page is read instead: {"dictionaries": a pattern of the language's own dictionaries'
    names, one of which the page must name, "level": a page with no heading of this level or above needs none}; the
    title must be in the language's script, and the page's categories are asked as before."""
    pg = _parse_page(title, text, rx)
    o = rx.d.get("orphan")
    if o and pg.outcome in ("not_language", "no_definition") and rx.script.search(title or ""):
        level = int(o.get("level") or 0)
        no_lang = level and not any(len(m.group(1)) <= level for m in
                                    (_HEADING.match(x.strip()) for x in (text or "").splitlines()) if m)
        names = o.get("dictionaries") and re.search(o["dictionaries"], text or "")
        if no_lang or names:
            whole = _parse_page(title, text, rx, whole=True)
            if whole.outcome in ("understood", "excluded"):
                # its definitions are a guess about pasted text, its form rows are not kept: ذخیره's page lists
                # پول under its plural heading
                whole.orphan, whole.forms = True, []
                return whole
    return pg


def _parse_page(title, text, rx, whole=False):
    pg = Page()
    if rx.redirect.match(text or ""):
        pg.outcome = "redirect"
        pg.target = rx.redirect.match(text).group(1).strip()
        return pg
    cats = _CAT.findall(text or "")
    lines = (text or "").splitlines()
    # the language's part: from its heading to a heading of its level or above that is neither a section nor a pos
    part, level, inside = [], 0, False
    for line in lines:
        m = _HEADING.match(line.strip())
        if m:
            n, ht = len(m.group(1)), heading_text(m.group(2))
            what = rx.heading(ht)[0]
            if what == "lang":
                inside, level = True, n
                continue
            if inside and n <= level and not what:
                inside = False
        elif rx.lang_line is not None and not inside and rx.lang_line.match(line.strip()):
            # a template line, not a heading, that opens the language ({{-hi-}})
            inside, level = True, 1
            continue
        if inside:
            part.append(line)
    if whole:
        part = list(lines)                   # the whole page (parse_page says when)
    if not part:
        pg.outcome = "not_language"
        return pg
    if rx.exclude is not None and any(rx.exclude.search(c) for c in cats) and \
            not (rx.keep is not None and any(rx.keep.search(c) for c in cats)):
        pg.outcome = "excluded"
        return pg
    body_text = "\n".join(part)
    pg.keys = _keys(body_text, rx.lemma_keys) if rx.lemma_keys else []
    if rx.page_forms and not re.search(r"^#", body_text, re.M):
        keys = _keys(body_text, rx.page_forms)
        if keys:
            # a page that is only an inflected form, named by root and pattern: its lemma is the page that conjugates
            # the same root by the same pattern, found when the whole dump is read
            pg.outcome = "form"
            pg.keyed = keys
            return pg
    if rx.see_also is not None and rx.see_also.search(body_text) and not re.search(r"^#", body_text, re.M):
        pg.outcome = "see_also"
        return pg
    entries = []
    cur = _Entry(title, page=title)
    # the vowel hint a pasted entry puts above every heading, (مُ تَ بِ), is the page word's
    if rx.hint is not None:
        for line in lines:
            if _HEADING.match(line.strip()):
                break
            hm = rx.hint.match(line.strip())
            if hm:
                cur.hint = hm.group(1).strip()
                break
    section = "pos"                      # definitions before any heading are the page word's
    tr_state = {"lang": None}            # UNSORTED: the language of a translations section's line before
    field = []
    idioms = []
    last_idiom = None
    records = []                         # the pasted dictionary's lines, a line or two per word

    def miss(got):
        pg.unknown_templates = getattr(pg, "unknown_templates", []) + got["unknown"]

    def settle(e):
        if not e.senses and getattr(e, "syn_line", None) is not None:
            e.senses.append(e.syn_line)
            pg.lines_read["synonym_line"] = pg.lines_read.get("synonym_line", 0) + 1

    def new(word, pos="", kind="", labels=()):
        nonlocal cur
        settle(cur)
        if cur.senses or cur.related:
            entries.append(cur)
        e = _Entry(word, pos, kind, list(labels) + field, page=title)
        e.said, e.hint = ("", "") if cur.senses else (cur.said, cur.hint)
        cur = e
        return e

    seen_pos = under_title = False
    for line in part:
        s = line.strip()
        if not s:
            continue
        m = _HEADING.match(s)
        if m:
            what, pos, kind, lab = rx.heading(heading_text(m.group(2)))
            if not what:
                what, pos, kind, lab = _own_heading(heading_text(m.group(2)), title, rx)
            under_title = what == "title"
            if what == "title":
                continue                         # the page's own word as a heading (کشور, رُسغ): the section goes on
            if not what and rx.pos_icon is not None and rx.pos_icon.search(m.group(2)):
                what = "pos"
            if not what:
                pg.unknown = getattr(pg, "unknown", []) + [heading_text(m.group(2))]
            if what == "pos":
                new(title, pos, kind, [lab] if lab else [])
                cur.under_heading = True              # M23: a line of synonyms is read only under a heading of its own
                section = "pos"
                seen_pos = True
            elif what == "skip":
                section = "skip"
            else:
                section = what or "other"
            tr_state["lang"] = None
            continue
        if rx.section_templates:
            st = re.match(r"^\{\{(-[^{}|]+-)\}\}\s*(.*)$", s)
            if st and st.group(1) in rx.section_templates:
                section = rx.section_templates[st.group(1)]
                if not st.group(2):
                    continue
                s = st.group(2)
        if s.startswith(";") and section not in ("translations",):
            sub = rx.heading(heading_text(plain(s[1:])).strip(" :"))[0]
            if sub in ("syn", "ant", "derived", "see", "translations", "skip"):
                section = sub
                continue
        here = section
        if section == "dictline" and rx.dict_lines is not None and re.match(r"#(?![#:*])", s) and \
                not rx.dict_lines.match(s):
            here = "pos"                          # a numbered line in the pasted dictionary's section is a sense
        elif section == "dictline" and rx.dict_lines is not None:
            if not s.startswith(("[[", "{{", "=")):
                if rx.dict_lines.match(s):
                    records.append(s)
                elif records and not s.startswith(rx.dict_lines.notes):
                    records[-1] += " " + s           # a line the paste broke in two
                elif not s.startswith(rx.dict_lines.notes):
                    pg.unread = getattr(pg, "unread", 0) + 1
            continue
        if section == "translations" and UNSORTED:
            for x in _unsorted_line(s, tr_state, rx):
                if x not in pg.unsorted:
                    pg.unsorted.append(x)
        if section in ("translations", "skip", "other"):
            continue
        ab = rx.abbreviation(s)
        if ab is not None and section in ("pos", "etym", "sound"):
            pos, lab = ab
            if cur.senses and pos:
                new(title, pos)
            elif pos:
                cur.pos = cur.pos or pos
            if lab:
                cur.labels.append(lab)
            section = "pos"
            continue
        if rx.headword_line is not None and rx.headword_line.match(s) and section == "pos":
            _t, got = templates_of(s, rx, title)
            if cur.senses and not rx.title_is_headword:
                new(title, cur.pos)
            if got["pos"] and not cur.pos:
                cur.pos = got["pos"]
            elif not cur.pos:
                hm = re.match(r"(?:\{\{[^|{}]*\|)?'''.*?'''(.*)", s)
                rest = plain(hm.group(1)).lstrip(" ،,(") if hm else ""
                for r, pos, kind, lab in rx.pos:
                    if pos != "skip" and rest and r.search(rest[:40]):
                        cur.pos = pos
                        break
            cur.labels.extend(x for x in got["labels"] if x not in cur.labels)
            continue
        if s.startswith("'''") and section == "pos":
            hw = plain(re.match(r"'''(.*?)'''", s).group(1)) if re.match(r"'''(.*?)'''", s) else ""
            said = rx.heading(heading_text(hw))[0] if hw else ""
            if said and _bare(hw, rx) not in _bare(title, rx) and _bare(title, rx) not in _bare(hw, rx):
                # a section's name written in bold ('ریشه‌شناسی', 'گونه‌های دیگر نوشتاری'): not the headword (the
                # lines after it are read as they were; a page whose own word is such a name, ترجمه, or holds it,
                # क्रियाधार on क्रियाधार (Substrate), keeps it)
                continue
            if hw and rx.script.search(hw) and rx.marks.search(hw) and len(_bare(title, rx)) >= 2 \
                    and _bare(hw, rx) == _bare(title, rx)[:-1]:
                # the title's vowelling, its last letter left out (the bold line تُ on تو, بِ on به, زَندِ on زنده: M19,
                # the read of seed 1233): the entry is the title's, the bold line its hint
                if cur.senses:
                    new(title, cur.pos, cur.kind_given)
                cur.hint = cur.hint or hw
                continue
            if hw and rx.script.search(hw) and rx.bold_headword_related and not _spelling_of(hw, title, rx):
                # M39: a bold line that is no spelling of the page's word (آوردن's «می ایستد», شم's فیزیک, a label in
                # bold): the entry stays the page's word
                continue
            if hw and rx.script.search(hw):
                if cur.senses:
                    new(hw, cur.pos, cur.kind_given)
                else:
                    cur.word = hw
            continue
        if rx.field is not None:
            fm = rx.field.match(s)
            if fm:
                field = [plain(fm.group(1)).strip()]
                cur.labels.extend(field)
                continue
        if rx.hint is not None and rx.hint.match(s) and section in ("pos", "sound"):
            h = rx.hint.match(s).group(1).strip()
            if cur.senses:
                new(title, cur.pos)
            cur.hint = cur.hint or h
            continue
        numbered = section == "sound" and not seen_pos and re.match(r"#(?![#:*])", s)   # read below as a sense or not
        if section == "sound" and rx.sound_templates and not cur.said and not numbered:
            for m in _INNER.finditer(s):
                name, pos, _n = targs(m.group(1))
                if name in rx.sound_templates and pos and rx.script.search(pos[0]):
                    cur.said = pos[0]
                    break
            continue
        if section == "sound" and not numbered:
            if s.startswith(("*", "/", "[")) and not cur.said:
                cur.said = _sound_line(s, rx)
            continue
        if section in ("syn", "ant", "derived", "see"):
            bold = re.match(r"[*#:]+\s*'''([^']+)'''", s)
            if bold and _fold(plain(bold.group(1))) == _fold(title):
                continue                 # the word described ('''X''' derived from the root ...), not a list
            if s[0] in "*#:":
                rel = section
                dm = _DEFINED.match(s) if rx.light and "{{" in s and rel == "derived" else None
                if dm:
                    # * {{l|fa|سلام کردن}}: (مصدر لازم) {{l|fa|درود گفتن}} به کسی: a compound verb with its meaning, as
                    # one written under the noun's own heading is: an entry of its own
                    word = plain(templates_of(dm.group(1), rx, title, listed=True)[0])
                    meaning, got = read_line(dm.group(2), rx, title)
                    if _compound_of(word, title, rx) and len(re.sub(r"[\W_]+", "", meaning)) >= 2:
                        meaning, labels = _label_of(meaning, rx)
                        idioms.append((word, meaning, labels + got["labels"], [], False))
                        pg.lines_read["compound_verbs"] = pg.lines_read.get("compound_verbs", 0) + 1
                        continue
                for w in _words_of(s, rx, title):
                    if rx.script.search(w):
                        if rel in ("syn", "ant") and cur.senses:
                            cur.senses[0].setdefault(rel, []).append(w)
                        elif _compound_of(w, title, rx):
                            cur.related.append(("compound-verb", w))      # *[[باران آمدن]] on باران
                        else:
                            cur.related.append((rel, w))
            continue
        if section == "plural":
            if s[0] in "*#":
                for w in _words_of(s, rx, title):
                    if rx.script.search(w):
                        pg.forms.append((w, cur.word, ["plural"]))
            continue
        if section in ("idioms", "proverbs") and rx.idiom_bullets and s.startswith("*") and not s.startswith("*:"):
            body_b, got_t = read_line(s.lstrip("* "), rx, title)
            miss(got_t)
            got_b = _idiom(body_b, title, rx) if body_b else None
            if got_b:
                idiom, meaning, fig = got_b
                if rx.d.get("idiom_lower_first") and idiom[:1].isupper() and not idiom[1:2].isupper():
                    idiom = idiom[0].lower() + idiom[1:]          # "Posar la mà a sobre" is posar la mà a sobre
                meaning, labels = _label_of(meaning, rx)
                labels += [x for x in got_t["labels"] if x not in labels]
                last_idiom = (idiom, meaning, labels, [], section == "proverbs")
                idioms.append(last_idiom)
            elif body_b:
                # a link to the idiom's own page ([[fer el llit]]): named, defined on its page
                for w_ in _words_of(s, rx, title):
                    if len(w_.split()) > 1:
                        cur.related.append(("proverb" if section == "proverbs" else "idiom", w_))
            continue
        if section == "pos" and not s.startswith(("#:", "#*", "##")) and rx.light:
            cv = _cv_line(s, title, rx)
            if cv:
                # a compound verb written under its noun's entry, with its meaning: its own entry, not a sense
                meaning, labels = _label_of(cv[1], rx)
                idioms.append((cv[0], meaning, labels, [], False))
                pg.lines_read["compound_verbs"] = pg.lines_read.get("compound_verbs", 0) + 1
                continue
        if not s.startswith("#"):
            if rx.synonym_lines and section == "pos" and cur is not None and not cur.senses \
                    and getattr(cur, "under_heading", False) \
                    and _SYN_LINE.fullmatch(s):
                # M23: a bare line of links under a part of speech with no numbered definition ([[گرامی]]، [[نازنین]]
                # on عزیز): the sense, by synonyms; every link a word of the language's script, never a category
                ws = [plain(w).strip() for w in re.findall(r"\[\[([^\]]+)\]\]", s)]
                if ws and all(":" not in w and rx.script.search(w) and not re.search(r"[A-Za-z]", w) for w in ws):
                    # kept aside: it is the sense only if the entry ends with no numbered definition (a link line
                    # above one, [[عاشق]] on عشق, is no sense)
                    if getattr(cur, "syn_line", None) is None:
                        cur.syn_line = {"gloss": "، ".join(ws), "labels": [], "examples": [], "gov": "", "syn": ws}
            continue
        marker = re.match(r"#+[:*]*", s).group(0)
        body, got = read_line(s[len(marker):], rx, title)
        miss(got)
        if got["examples"] and (":" in marker or "*" in marker):
            body = " ".join([body] + got["examples"]).strip()
        if got["lists"] and cur.senses and section == "pos":
            for rel, w in got["lists"]:                   # #: {{syn|hi|शाम|संध्या}}: the synonyms of the sense above
                if rx.script.search(w):
                    cur.senses[-1].setdefault(rel, []).append(w)
        if got["forms"] and ":" not in marker:
            for lemma, tags in got["forms"]:
                if rx.script.search(cur.word):
                    pg.forms.append((cur.word, lemma, tags))
            if len(re.sub(r"[\W_]+", "", body)) < 2:
                continue
        if not body:
            if got["unknown"] and ":" not in marker and "*" not in marker and section in ("pos", "etym"):
                pg.lines_read["lost_to_an_unknown_template"] = pg.lines_read.get("lost_to_an_unknown_template", 0) + 1
            continue
        if section in ("idioms", "proverbs"):
            if ":" in marker or "*" in marker:
                if last_idiom is not None and marker.count(":") < 2:
                    last_idiom[3].append({"text": body, "ref": ""})
                continue
            got_t, got = got, _idiom(body, title, rx)
            if not got and rx.head_sign and rx.head_sign in body:
                for seg in re.split(r"\s*؛\s*", body):          # "(عامیانه): موفق. ؛ ~ بچه کنایه از ...": its own part
                    if rx.head_sign in seg:
                        got = _idiom(seg.replace(rx.head_sign, title).strip(), title, rx)
                        if got:
                            break
            if got:
                idiom, meaning, fig = got
                meaning, labels = _label_of(meaning, rx)
                if fig and rx.fig_label and rx.fig_label not in labels:
                    labels.append(rx.fig_label)
                labels += [x for x in got_t["labels"] if x not in labels]
                last_idiom = (idiom, meaning, labels, [], section == "proverbs")
                idioms.append(last_idiom)
            else:
                last_idiom = None
                how = _example_line(body, rx)
                if how and how[0] == "senses":
                    cur.senses.append({"gloss": body.strip(" ."), "labels": [], "examples": [], "gov": "",
                                       "syn": how[1]})
                    pg.lines_read[how[0]] = pg.lines_read.get(how[0], 0) + 1
                elif how and not entries and len(cur.senses) == 1:
                    # a quotation of a page with one entry of one sense: that sense's
                    cur.senses[0]["examples"].append(how[1])
                    pg.lines_read[how[0]] = pg.lines_read.get(how[0], 0) + 1
                else:
                    # a line with no marker ("دست‌داشتن دخالت داشتن."): where the idiom ends is not written; a
                    # quotation of a word of several senses: which sense it shows is not written. Not kept.
                    pg.unread = getattr(pg, "unread", 0) + 1
                    pg.unread_lines = getattr(pg, "unread_lines", []) + [body]
            continue
        if section == "etym" and rx.etym_defs:
            section = "pos"
        if section == "sound" and not seen_pos and ":" not in marker and "*" not in marker and _reads_as_text(body, rx):
            # a definition written under the pronunciation on a page with no part of speech heading (بچه); a line
            # of syllables (خَ جِ) or a romanisation is not one; the entry is the page word's, not a bold line's above
            section = "pos"
            if not cur.senses:
                new(title, cur.pos)
        if section != "pos" and here != "pos":
            continue
        bold = re.search(r"'''([^']+)'''", s)
        if under_title and bold and _bare(plain(bold.group(1)), rx) == _bare(title, rx):
            continue                              # under the word as a heading, a sentence that uses it: an example
        if ":" in marker or "*" in marker:
            if "{{" in s and _ONLY_A_PLACE.fullmatch(body):
                continue                          # {{قرآن|الأعراف|57}}: where a verse is, without the verse: no example
            if cur.senses:
                ex = cur.senses[-1].setdefault("examples", [])
                if marker.count(":") >= 2 and ex:
                    ex[-1]["trans"] = ex[-1].get("trans") or body
                else:
                    ex.append(dict({"text": body, "ref": got["ref"]}, **({"trans": got["trans"]} if got["trans"] else {})))
            continue
        # ".#واژه ...": a second numbered line the page glued to the end of this one; this sense ends there and the
        # glued line is not read (which sense or note it is, its lost line break no longer says)
        glued = re.split(r"(?<=[.!?؟])\s*#(?![#:*])", body, maxsplit=1)
        if len(glued) == 2:
            body = glued[0]
            pg.unread = getattr(pg, "unread", 0) + 1
            pg.unread_lines = getattr(pg, "unread_lines", []) + [glued[1]]
        if rx.not_a_sense is not None and rx.not_a_sense.search(body):
            pg.lines_read["not_a_sense"] = pg.lines_read.get("not_a_sense", 0) + 1
            continue
        if rx.head_sign and rx.head_sign in body:
            # "خواسته، دارایی. ؛~ خور کردن ...": after ؛ the page's sign starts another headword; the sense ends there
            segs = re.split(r"\s*؛\s*(?=%s)" % re.escape(rx.head_sign), body)
            body = segs[0].strip(" ؛")
            for seg in segs[1:]:
                got_i = _idiom(seg.replace(rx.head_sign, title).strip(), title, rx)
                if got_i:
                    idioms.append((got_i[0], got_i[1], [], [], False))
                else:
                    pg.unread = getattr(pg, "unread", 0) + 1
                    pg.unread_lines = getattr(pg, "unread_lines", []) + [seg]
            if not body:
                continue
        gloss, labels = _label_of(body, rx)
        gloss = re.sub(r"(?:\s*[.。]){2,}\s*$", ".", gloss.lstrip("،,.؛;:： ")).strip()
        if not re.search(r"[^\W\d_]", gloss):
            continue                              # marks only ("# # <!--...-->": the definition left in a comment)
        # a sense that is its headword defines nothing (شدم: شدم); a parenthesis left open is a grammar note
        # ("(ادات احتمال.")
        if gloss and (_fold(gloss.strip(" .")) == _fold(title) or
                      gloss.startswith("(") and ")" not in gloss and len(gloss.split()) <= 4):
            pg.lines_read["not_a_sense"] = pg.lines_read.get("not_a_sense", 0) + 1
            continue
        labels += [x for x in got["labels"] if x not in labels]
        if got["pos"] and not cur.pos:
            cur.pos = got["pos"]
        cur.related.extend(got["see"])
        if gloss:
            gm = rx.gov.search(gloss) if rx.gov is not None else None
            cur.senses.append({"gloss": gloss, "labels": labels,
                               "examples": [{"text": x, "ref": ""} for x in got["examples"]],
                               "gov": gm.group(1).strip() if gm else ""})
    settle(cur)
    if cur.senses or cur.related:
        entries.append(cur)
    for rec in records:
        got_dl = _dict_line(rec, rx, rx.dict_lines, title)
        if got_dl is None:
            pg.unread = getattr(pg, "unread", 0) + 1
            continue
        pg.dict_entries = getattr(pg, "dict_entries", []) + got_dl[0]
        pg.redirects = getattr(pg, "redirects", []) + got_dl[1]
    if rx.not_a_sense is not None:
        # what says it is something else, wherever the page wrote it: a sense, or an example under one (Persian's
        # etymology essays, "#:سال به زبان معیار باستان ..."), counted with the lines read as not a sense
        for e in entries:
            for sn in e.senses:
                ex = [x for x in sn["examples"]
                      if not rx.not_a_sense.search(x["text"] if isinstance(x, dict) else x)]
                pg.lines_read["not_a_sense"] = pg.lines_read.get("not_a_sense", 0) + len(sn["examples"]) - len(ex)
                sn["examples"] = ex
            left = [sn for sn in e.senses if not rx.not_a_sense.search(sn["gloss"])]
            pg.lines_read["not_a_sense"] = pg.lines_read.get("not_a_sense", 0) + len(e.senses) - len(left)
            e.senses = left
    # an idiom is an entry of its own, with its meaning as its sense, and its parent names it (`related`)
    kept = [e for e in entries if e.senses]
    if not kept and pg.keys and rx.d.get("lemma_without_senses"):
        # a lemma page whose senses the dump does not hold (they are drawn in from elsewhere): kept as a lemma, its
        # part of speech and its pronunciation, so the forms that name it reach it
        first = entries[0] if entries else cur
        first.word = title
        first.lemma_only = True
        kept = [first]
    head = next((e for e in kept if _fold(e.word) == _fold(title)), kept[0] if kept else None)
    def kind_of(idiom, prov):
        two = idiom.split()
        return "proverb" if prov else "compound-verb" if (len(two) == 2 and two[-1] in rx.light) or \
            _compound_of(idiom, title, rx) else "idiom"
    for idiom, _m, _l, _x, prov in idioms:
        if head is not None:
            head.related.append((kind_of(idiom, prov), idiom))
    out = [e.out(rx) for e in kept] + getattr(pg, "dict_entries", [])
    for idiom, meaning, labels, ex, prov in idioms:
        out.append({"word": idiom, "pos": "", "kind": kind_of(idiom, prov), "sound": "", "hint": "", "labels": [],
                    "page": title, "senses": [{"gloss": meaning, "labels": labels, "examples": ex}], "related": []})
    if pg.keys and rx.d.get("lemma_keys_pos"):
        for e in out:
            e["pos"] = e["pos"] or rx.d["lemma_keys_pos"]
    if rx.headword_in_script:
        # a word of another language defined in this one (an English term in a glossary of science) is not an entry
        out = [e for e in out if rx.script.search(e["word"])]
        if not out and not rx.script.search(title):
            pg.outcome = "not_language"
            return pg
    if not out and rx.prose_defs:
        sentence = _prose_sentence(part, rx, title)
        if sentence:
            e = _Entry(title, page=title).out(rx)
            e["senses"] = [{"gloss": sentence, "labels": [PROSE], "examples": [], "gov": ""}]
            out = [e]
            pg.lines_read["prose"] = pg.lines_read.get("prose", 0) + 1
    pg.entries = out
    pg.outcome = "understood" if out else "no_definition"
    if not out and pg.forms:
        pg.outcome = "form"                  # a page that only says whose form it is: form rows, no entry
    if not out and getattr(pg, "redirects", None):
        pg.outcome = "redirect"
        pg.target = pg.redirects[0][1]
    if out and all(not e["senses"] for e in out):
        pg.outcome = "lemma_only"
    pg.part = part
    return pg


# ---------------------------------------------------------------- the dump

def pages(path):
    """(title, text) of every article (namespace 0) of a dump, as it streams."""
    with bz2.open(path) as fh:
        for _ev, el in ET.iterparse(fh, events=("end",)):
            if not el.tag.endswith("}page"):
                continue
            ns = el.find("./{*}ns")
            if ns is not None and ns.text == "0":
                t = el.find("./{*}title")
                r = el.find("./{*}revision/{*}text")
                yield (t.text if t is not None else ""), (r.text if r is not None else "") or ""
            el.clear()


def own_text(gloss, rx):
    """Is a definition written in the edition's own script (most of its letters)?"""
    letters = [ch for ch in gloss if ch.isalpha()]
    if not letters:
        return False
    return sum(1 for ch in letters if rx.script.match(ch)) * 2 >= len(letters)


def _clean_glosses(e, rx, own):
    """The recipe's `gloss_strip` and `gloss_drop` on every sense of an entry, as it is written; counted."""
    if rx.gloss_strip is None and rx.gloss_drop is None:
        return
    left, words = [], []
    for sn in e.get("senses") or ():
        g = sn["gloss"]
        if rx.gloss_strip is not None and rx.gloss_strip.search(g):
            g = re.sub(r"\s+", " ", rx.gloss_strip.sub(" ", g))
            g = re.sub(r"(?:\s*।){2,}", " ।", g).strip()
        if not g.strip(" ।.") or (rx.gloss_drop is not None and rx.gloss_drop.match(g)):
            own["senses_read_as_grammar_marks"] = own.get("senses_read_as_grammar_marks", 0) + 1
            # the page's list of synonyms is kept on its first sense: it goes to the next one, not out with this one
            words += [(k, x) for k in ("syn", "ant") for x in sn.get(k) or ()]
            continue
        if g != sn["gloss"]:
            own["glosses_cleaned_of_marks"] = own.get("glosses_cleaned_of_marks", 0) + 1
            sn["gloss"] = g
        left.append(sn)
    for k, x in words:
        if left:
            left[0].setdefault(k, []).append(x)
        else:
            e.setdefault("related", []).append((k, x))
    e["senses"] = left


def read_dump(path, code, recipe, w, meter=None, size=None, seed=1):
    """Every page of the dump through the recipe into the Writer `w`; -> the yield: pages read, each outcome
    counted, how many entries are words of the language defined in it, and a sample of the pages not read."""
    rx = load_recipe(recipe)
    count = {"pages": 0, "redirect": 0, "not_language": 0, "excluded": 0, "no_definition": 0, "understood": 0}
    if rx.page_forms:
        count["form"] = 0
    if rx.see_also is not None:
        count["see_also"] = 0
    if rx.d.get("lemma_without_senses"):
        count["lemma_only"] = 0
    keyed, lemma_of = [], {}
    own = {"entries_own_script": 0, "defined_in_language": 0, "idioms": 0, "compounds": 0, "sounds": 0,
           "hints": 0, "senses": 0, "example_lines_not_split": 0}
    rng = random.Random(seed)
    unread, seen_unread = [], 0
    unknown, templates = {}, {}
    raw = open(path, "rb")
    try:
        with bz2.open(raw) as fh:
            for _ev, el in ET.iterparse(fh, events=("end",)):
                if not el.tag.endswith("}page"):
                    continue
                ns = el.find("./{*}ns")
                if ns is None or ns.text != "0":
                    el.clear()
                    continue
                t = el.find("./{*}title")
                r = el.find("./{*}revision/{*}text")
                title, text = (t.text if t is not None else "") or "", (r.text if r is not None else "") or ""
                el.clear()
                count["pages"] += 1
                if meter is not None and count["pages"] % 1000 == 0:
                    meter.at(min(raw.tell(), size or raw.tell()))
                pg = parse_page(title, text, rx)
                count[pg.outcome] = count.get(pg.outcome, 0) + 1
                for f, target in getattr(pg, "redirects", ()):
                    w.redirect(f, target)                       # a pasted line that only says "see X"
                if pg.outcome == "redirect":
                    if not getattr(pg, "redirects", None):
                        w.redirect(title, pg.target)
                    continue
                if UNSORTED and pg.unsorted:
                    w.unsorted(title, pg.unsorted)
                if pg.outcome == "form" and getattr(pg, "keyed", None):
                    keyed.extend((title, k) for k in pg.keyed)
                    continue
                if pg.entries:
                    for k in pg.keys:
                        lemma_of.setdefault(k, pg.entries[0]["word"])
                if pg.outcome == "no_definition":
                    seen_unread += 1
                    snippet = re.sub(r"\n{2,}", "\n", "\n".join(
                        x for x in pg.part if not x.lstrip().startswith(("*[[", "* [[", "[[رده", "*{{"))))[:400]
                    if len(unread) < SAMPLES:
                        unread.append({"page": title, "text": snippet})
                    elif rng.random() < SAMPLES / seen_unread:
                        unread[rng.randrange(SAMPLES)] = {"page": title, "text": snippet}
                own["example_lines_not_split"] += getattr(pg, "unread", 0)
                for k, v in pg.lines_read.items():
                    own["example_lines_read_as_" + k] = own.get("example_lines_read_as_" + k, 0) + v
                for h in getattr(pg, "unknown", ()):
                    unknown[h] = unknown.get(h, 0) + 1
                for h in getattr(pg, "unknown_templates", ()):
                    templates[h] = templates.get(h, 0) + 1
                for f, lemma, tags in pg.forms:
                    w.form(f, lemma, tags)
                for e in pg.entries:
                    _clean_glosses(e, rx, own)
                    if w.add(e) is None:
                        continue
                    if rx.script.search(e["word"]):
                        own["entries_own_script"] += 1
                        if any(own_text(s["gloss"], rx) for s in e["senses"]):
                            own["defined_in_language"] += 1
                    own["senses"] += len(e["senses"])
                    own["idioms"] += e["kind"] in ("idiom", "proverb")
                    own["compounds"] += e["kind"] == "compound-verb"
                    own["sounds"] += bool(e["sound"])
                    own["hints"] += bool(e["hint"]) and not e["sound"]
    finally:
        raw.close()
    if rx.page_forms:
        # the inflected forms named by root and pattern, now that every lemma page has been read
        found = 0
        for f, k in keyed:
            lemma = lemma_of.get(k)
            if lemma:
                w.form(f, lemma, ["form"])
                found += 1
        own["forms_by_root_and_pattern"] = found
        own["forms_without_their_lemma_page"] = len(keyed) - found
    top = sorted(unknown.items(), key=lambda kv: -kv[1])[:25]
    own["templates_unknown"] = sum(templates.values())
    return dict(count, **own, unknown_headings=dict(top), unread_sample=unread,
                unknown_templates=dict(sorted(templates.items(), key=lambda kv: -kv[1])[:25]))


def main(argv=None):
    """python3 lib/wikiparse.py DUMP RECIPE PAGE...   what the recipe makes of the named pages (a trial)."""
    a = list(argv if argv is not None else sys.argv[1:])
    if len(a) < 3:
        print(main.__doc__)
        return 2
    rx = load_recipe(a[1])
    want = set(a[2:])
    for title, text in pages(a[0]):
        if title in want:
            pg = parse_page(title, text, rx)
            print(json.dumps({"page": title, "outcome": pg.outcome, "entries": pg.entries, "forms": pg.forms},
                             ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
