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

NEVER READ: the translations sections.  Many pages carry long unsorted lists of English words there, which are not
to be trusted (the brief).  The engine does not read a line under such a heading.

Standard library only: the dump is bz2 XML, read as it streams, a page at a time.
"""
import bz2
import json
import os
import random
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)

_HEADING = re.compile(r"^(={1,6})\s*(.*?)\s*\1\s*$")
_FILE = re.compile(r"\[\[\s*(?:file|image|تصویر|پرونده|چیز|فایل)\s*:[^\[\]]*(?:\[\[[^\]]*\]\][^\[\]]*)*\]\]", re.I)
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
        self.light = list(d.get("light_verbs") or ())
        self.joined_min = int(d.get("joined_light_verb_min") or 3)
        self.seps = re.compile(d.get("list_seps") or r"[,;]")
        self.etym_defs = bool(d.get("etym_definitions"))
        self.pos_icon = re.compile(d["pos_icon"], re.I) if d.get("pos_icon") else None
        self.abbr = re.compile(d["abbreviation"]) if d.get("abbreviation") else None
        self.abbrs = dict(d.get("abbreviations") or {})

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


def heading_text(text):
    t = _FILE.sub("", text or "")
    t = _LINK.sub(lambda m: m.group(2), t)
    return re.sub(r"\s+", " ", t.replace("'''", "")).strip(" :=")


# ---------------------------------------------------------------- one page

class Page:
    """What the engine made of one page: entries, and an outcome."""

    def __init__(self):
        self.entries = []
        self.outcome = ""
        self.forms = []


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


def _words_of(line, rx):
    t = plain(line.lstrip("*#: "))
    return [w.strip(" .") for w in rx.seps.split(t) if w.strip(" .") and len(w.split()) <= 5]


class _Entry:
    def __init__(self, word, pos="", kind="", labels=(), page=""):
        self.word, self.pos, self.kind_given = word, pos, kind
        self.labels = list(labels)
        self.page = page
        self.said, self.hint = "", ""
        self.senses, self.related = [], []

    def out(self, rx):
        sound, hint = _sound(self.said, self.word, rx)
        return {"word": self.word, "pos": self.pos, "kind": _kind(self.word, self.pos, self.kind_given, rx),
                "sound": sound, "hint": self.hint or hint, "labels": self.labels, "page": self.page,
                "senses": self.senses, "related": self.related}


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


def _fold(s):
    return re.sub(r"[\s\u200c\u064b-\u0652]", "", s)


def _idiom(text, head, rx):
    """(idiom, meaning, figurative) of an examples-section line, or None."""
    for n, r in enumerate(rx.idiom_split):
        m = r.search(text)
        if not m:
            continue
        left, right = text[:m.start()].strip(" .،:："), text[m.end():].strip()
        if left and right and len(left.split()) <= rx.idiom_max and _fold(head) in _fold(left) and left != head:
            return left, right, n == 0
        return None
    if rx.comma_max:
        left, sep, right = text.partition("،")
        left, right = left.strip(), right.strip(" .")
        if sep and right and len(left.split()) <= rx.comma_max and _fold(head) in _fold(left) and left != head:
            return left, right, False
    return None


def parse_page(title, text, rx):
    """One page's wikitext -> Page.  outcome: redirect | not_language | excluded | no_definition | understood."""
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
        if inside:
            part.append(line)
    if not part:
        pg.outcome = "not_language"
        return pg
    if rx.exclude is not None and any(rx.exclude.search(c) for c in cats) and \
            not (rx.keep is not None and any(rx.keep.search(c) for c in cats)):
        pg.outcome = "excluded"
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
    field = []
    idioms = []
    last_idiom = None

    def new(word, pos="", kind="", labels=()):
        nonlocal cur
        if cur.senses or cur.related:
            entries.append(cur)
        e = _Entry(word, pos, kind, list(labels) + field, page=title)
        e.said, e.hint = ("", "") if cur.senses else (cur.said, cur.hint)
        cur = e
        return e

    for line in part:
        s = line.strip()
        if not s:
            continue
        m = _HEADING.match(s)
        if m:
            what, pos, kind, lab = rx.heading(heading_text(m.group(2)))
            if not what and rx.pos_icon is not None and rx.pos_icon.search(m.group(2)):
                what = "pos"
            if not what:
                pg.unknown = getattr(pg, "unknown", []) + [heading_text(m.group(2))]
            if what == "pos":
                new(title, pos, kind, [lab] if lab else [])
                section = "pos"
            elif what == "skip":
                section = "skip"
            else:
                section = what or "other"
            continue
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
        if s.startswith("'''") and section == "pos":
            hw = plain(re.match(r"'''(.*?)'''", s).group(1)) if re.match(r"'''(.*?)'''", s) else ""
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
        if section == "sound":
            if s.startswith(("*", "/", "[")) and not cur.said:
                cur.said = _sound_line(s, rx)
            continue
        if section in ("syn", "ant", "derived", "see"):
            if s[0] in "*#:":
                rel = section
                for w in _words_of(s, rx):
                    if rx.script.search(w):
                        if rel in ("syn", "ant") and cur.senses:
                            cur.senses[0].setdefault(rel, []).append(w)
                        else:
                            cur.related.append((rel, w))
            continue
        if section == "plural":
            if s[0] in "*#":
                for w in _words_of(s, rx):
                    if rx.script.search(w):
                        pg.forms.append((w, cur.word))
            continue
        if not s.startswith("#"):
            continue
        marker = re.match(r"#+[:*]*", s).group(0)
        body = plain(s[len(marker):])
        if not body:
            continue
        if section in ("idioms", "proverbs"):
            if ":" in marker or "*" in marker:
                if last_idiom is not None and marker.count(":") < 2:
                    last_idiom[3].append({"text": body, "ref": ""})
                continue
            got = _idiom(body, title, rx)
            if got:
                idiom, meaning, fig = got
                meaning, labels = _label_of(meaning, rx)
                if fig and rx.fig_label and rx.fig_label not in labels:
                    labels.append(rx.fig_label)
                last_idiom = (idiom, meaning, labels, [], section == "proverbs")
                idioms.append(last_idiom)
            else:
                # a line with no marker ("دست‌داشتن دخالت داشتن."): where the idiom ends is not written; not kept
                last_idiom = None
                pg.unread = getattr(pg, "unread", 0) + 1
                pg.unread_lines = getattr(pg, "unread_lines", []) + [body]
            continue
        if section == "etym" and rx.etym_defs:
            section = "pos"
        if section != "pos":
            continue
        if ":" in marker or "*" in marker:
            if cur.senses:
                ex = cur.senses[-1].setdefault("examples", [])
                if marker.count(":") >= 2 and ex:
                    ex[-1]["trans"] = ex[-1].get("trans") or body
                else:
                    ex.append({"text": body, "ref": ""})
            continue
        gloss, labels = _label_of(body, rx)
        if gloss:
            cur.senses.append({"gloss": gloss, "labels": labels, "examples": []})
    if cur.senses or cur.related:
        entries.append(cur)
    # an idiom is an entry of its own, with its meaning as its sense, and its parent names it (`related`)
    kept = [e for e in entries if e.senses]
    head = next((e for e in kept if _fold(e.word) == _fold(title)), kept[0] if kept else None)
    def kind_of(idiom, prov):
        two = idiom.split()
        return "proverb" if prov else "compound-verb" if len(two) == 2 and two[-1] in rx.light else "idiom"
    for idiom, _m, _l, _x, prov in idioms:
        if head is not None:
            head.related.append((kind_of(idiom, prov), idiom))
    out = [e.out(rx) for e in kept]
    for idiom, meaning, labels, ex, prov in idioms:
        out.append({"word": idiom, "pos": "", "kind": kind_of(idiom, prov), "sound": "", "hint": "", "labels": [],
                    "page": title, "senses": [{"gloss": meaning, "labels": labels, "examples": ex}], "related": []})
    pg.entries = out
    pg.outcome = "understood" if out else "no_definition"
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


def read_dump(path, code, recipe, w, meter=None, size=None, seed=1):
    """Every page of the dump through the recipe into the Writer `w`; -> the yield: pages read, each outcome
    counted, how many entries are words of the language defined in it, and a sample of the pages not read."""
    rx = load_recipe(recipe)
    count = {"pages": 0, "redirect": 0, "not_language": 0, "excluded": 0, "no_definition": 0, "understood": 0}
    own = {"entries_own_script": 0, "defined_in_language": 0, "idioms": 0, "compounds": 0, "sounds": 0,
           "hints": 0, "senses": 0, "example_lines_not_split": 0}
    rng = random.Random(seed)
    unread, seen_unread = [], 0
    unknown = {}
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
                count[pg.outcome] += 1
                if pg.outcome == "redirect":
                    w.redirect(title, pg.target)
                    continue
                if pg.outcome == "no_definition":
                    seen_unread += 1
                    snippet = re.sub(r"\n{2,}", "\n", "\n".join(
                        x for x in pg.part if not x.lstrip().startswith(("*[[", "* [[", "[[رده", "*{{"))))[:400]
                    if len(unread) < SAMPLES:
                        unread.append({"page": title, "text": snippet})
                    elif rng.random() < SAMPLES / seen_unread:
                        unread[rng.randrange(SAMPLES)] = {"page": title, "text": snippet}
                own["example_lines_not_split"] += getattr(pg, "unread", 0)
                for h in getattr(pg, "unknown", ()):
                    unknown[h] = unknown.get(h, 0) + 1
                for f, lemma in pg.forms:
                    w.form(f, lemma, ["plural"])
                for e in pg.entries:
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
    top = sorted(unknown.items(), key=lambda kv: -kv[1])[:25]
    return dict(count, **own, unknown_headings=dict(top), unread_sample=unread)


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
