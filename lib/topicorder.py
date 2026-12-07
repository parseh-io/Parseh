#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The order the Words door offers a pack's topics in (a0.8.1, workstream 9; docs/words.md "The order of the topics").

WHY AN ORDER OF ITS OWN.  A pack's topics come from several sources (lib/wordpack.py topics_of: Wiktionary's labels,
ARASAAC's categories, WordNet's classes, the learner's own books and videos), and the door listed them by name, where a
capital sorts before every small letter: Persian opened with "Islam", a label Wiktionary's editors gave to 108 of its
words, ahead of "food" and "family".  How thoroughly one field was tagged says nothing of what a beginner needs; so the
order is made here, at READ time (a pack built in a0.8.0 shows it with no rebuild), by one rule for every language:

  1. "Added by me" (wordstore.topics puts it first; not ordered here);
  2. the EVERYDAY topics, in the fixed order of EVERYDAY below (the owner's list first: basic concepts, food, family,
     the body, the house, time, numbers, colours, travel, work; then clothes, feelings, animals, nature and weather,
     school, leisure, common verbs, the little words of grammar), those the pack has, each row's first topic
     before any row's second (`order`);
  3. the learner's own books and videos (`book:<slug>`, `video:<id>`), by title: their own choice, never moved down
     as sensitive whatever their title says;
  4. every other topic, by how common its words are (the median rank of its words), never by how many were tagged;
  5. last, the topics of a SENSITIVE kind (one list, SENSITIVE below), also by how common their words are.

Nothing is hidden: a sensitive topic is offered under its own name, lower down, and works as a filter as before.
Names are compared folded (`folded`): lower case, WordNet's "noun." dropped, hyphens and underscores as spaces.
"""
import re

# ---------------------------------------------------------------- the everyday topics, in order
# Each row is one place in the order; the names in it are the sources' own names for that thing (ARASAAC's
# categories, WordNet's classes, Wiktionary's labels), folded.  A name ending in "*" is a prefix.
EVERYDAY = (
    ("basic concepts", "basic needs", "core vocabulary*", "usual verbs", "polite set expression"),
    ("food", "fruit", "vegetable", "beverage", "drink", "meat", "feeding", "cookery", "cooking", "baking",
     "traditional dish", "processed food", "gastronomy", "crockery", "utensil", "verb.consumption"),
    ("family", "person", "people", "person according to their age", "child", "adult", "marital status"),
    ("body", "human anatomy", "senses", "body sensation", "verb.body", "corporal hygiene", "hygiene product"),
    ("house", "home", "room", "building room", "furniture", "appliance", "electrical appliance",
     "residential building", "container", "cleaning product", "household"),
    ("time", "day time", "unit of time", "adverb of time", "routine", "calendar", "season", "summer"),
    ("number", "numbers", "numeral adjective", "quantity", "measurement unit"),
    ("color", "colour", "colors", "colours", "shape"),
    ("travel", "tourism", "transport", "mode of transport", "land transport", "aerial transport", "water transport",
     "transport services", "vehicle", "vehicles", "place", "location", "urban area", "rural area", "street furniture",
     "country", "beach"),
    ("work", "professional", "work tool", "worksite", "work organization", "trade", "money", "shop", "commerce"),
    ("clothes", "clothing", "footwear", "accessories", "jewelry", "costume", "fashion"),
    ("feeling", "feelings", "emotion", "verb.emotion", "expression"),
    ("animal", "domestic animal", "pet", "pets", "bird", "mammal", "insect", "wild animal", "farm animal"),
    ("weather", "atmospheric phenomena", "plant", "tree", "flower", "landform", "mountain", "sea and oceans",
     "natural habitat", "verb.weather"),
    ("education", "students", "educational material", "educational space", "subject", "school"),
    ("sport", "games", "toy", "music", "hobbies", "physical exercise", "outdoor activity", "social event",
     "birthday", "show", "leisure"),
    ("verb.motion", "movement", "verb.communication", "communication", "verb.perception", "verb.possession",
     "verb.contact", "verb.change", "verb.cognition", "verb.social", "verb.creation", "verb.competition",
     "verb.stative"),
    ("pronoun", "indefinite pronoun", "interrogative pronoun", "preposition", "conjunction", "adverb",
     "adverb of manner", "adverb of place", "adjective", "qualifying adjective"),
)

# ---------------------------------------------------------------- the sensitive kinds: never among the first
# kind -> the folded names of its topics; a name ending in "*" is a prefix, one starting with "*" is a part of the
# name.  One list for every language (the owner: "check whether other languages have the like").
SENSITIVE = {
    "religion": ("religion", "religious*", "*relig*", "theology", "mysticism", "sufism", "islam*", "christian*",
                 "catholic*", "roman catholicism", "protestant*", "orthodoxy", "eastern orthodoxy", "buddhism",
                 "buddhist*", "shinto*", "hinduism", "hindu*", "judaism", "jewish*", "zoroastrianism", "biblical",
                 "bible", "quran", "taoism", "confucianism", "jainism", "sikhism", "bahai*", "paganism", "occult",
                 "spiritualism", "mormonism", "ecclesiastical", "liturgy", "astrology", "tarot"),
    "politics, war and the military": (
        "politics", "political*", "government", "ideology", "communism", "fascism", "nazism", "socialism",
        "marxism", "anarchism", "war", "military", "weapon", "weapons", "weaponry", "firearms", "security and defense",
        "army", "navy", "espionage", "terrorism", "crime"),
    "sexuality, vulgar and offensive terms, slurs": (
        "sex", "sexuality", "lgbt*", "vulgar", "offensive", "derogatory", "slur", "slurs", "ethnic slur*", "obscene",
        "pornography", "erotica", "swear words", "profanity", "bdsm", "prostitution"),
    "drugs": ("drugs", "recreational drugs", "narcotics", "cannabis", "smoking", "tobacco"),
    "death and disease": ("death", "disease", "diseases", "illness", "pathology", "oncology", "covid 19", "symptom",
                          "epidemiology", "virology", "funeral"),
    "ethnic and national groups": ("ethnicity", "ethnic groups", "ethnonyms", "demonyms", "nationalities", "peoples",
                                   "tribes"),
    "narrow specialist fields": (
        "heraldry", "mythology", "taxonomy", "nomenclature", "numismatics", "philately", "cytology", "ichthyology",
        "entomology", "mycology", "ornithology", "mineralogy", "metallurgy", "crystallography", "biochemistry",
        "organic chemistry", "inorganic chemistry", "immunology", "neuroanatomy", "neurology", "neuroscience",
        "microbiology", "pharmacology", "genetics", "linear algebra", "trigonometry", "algebra", "statistics",
        "set theory", "electromagnetism", "optics", "prosody", "phonology", "phonetics", "linguistics", "grammar",
        "orthography", "typography", "printing", "officialese", "nautical", "nobility", "monarchy", "anatomy",
        "physiology", "neuroanatomy", "obstetrics", "odontology", "ophthalmology", "equine assisted therapy",
        "library science", "prehistory", "archaeology", "human sciences", "natural sciences", "physical sciences",
        "social science", "sciences", "shogi", "sumo", "mahjong", "fencing", "baseball", "softball", "cricket",
        "golf", "card games", "board games"),
}


def folded(name):
    """A topic's name as this module compares it: lower case, WordNet's "noun." dropped, hyphens and underscores as
    spaces ("noun.food" -> "food", "Roman-Catholicism" -> "roman catholicism")."""
    n = str(name or "").strip().lower()
    if n.startswith("noun."):
        n = n[5:]
    return re.sub(r"\s+", " ", re.sub(r"[-_]", " ", n)).strip()


def _matches(name, pattern):
    if pattern.startswith("*") and pattern.endswith("*"):
        return pattern[1:-1] in name
    if pattern.endswith("*"):
        return name.startswith(pattern[:-1])
    return name == pattern


_EVERYDAY = [[folded(p) if not p.endswith("*") else folded(p[:-1]) + "*" for p in row] for row in EVERYDAY]
_SENSITIVE = {k: [p if "*" in p else folded(p) for p in v] for k, v in SENSITIVE.items()}


def sensitive_kind(name):
    """The sensitive kind a topic is of (a key of SENSITIVE), or None."""
    n = folded(name)
    for kind, pats in _SENSITIVE.items():
        if any(_matches(n, p) for p in pats):
            return kind
    return None


def everyday_place(name):
    """(row, place in the row) of an everyday topic in EVERYDAY, or None.  A sensitive name is never everyday."""
    n = folded(name)
    if sensitive_kind(n):
        return None
    for i, row in enumerate(_EVERYDAY):
        for j, p in enumerate(row):
            if _matches(n, p):
                return (i, j)
    return None


def own(topic):
    """A topic of the learner's own books and videos (wordpack's `book:<slug>`, `video:<id>`)."""
    return str(topic or "").startswith(("book:", "video:"))


def group_of(topic):
    """Where a topic stands: 0 everyday, 1 the learner's own, 2 the rest, 3 sensitive."""
    if own(topic):
        return 1
    if everyday_place(topic) is not None:
        return 0
    return 3 if sensitive_kind(topic) else 2


def order(rows, commonness=None):
    """`rows` (dicts with "topic" and "name") in the door's order.  `commonness`: topic -> a number, smaller for a
    topic whose words are commoner (wordstore: the median rank of its words); a topic without one comes after.

    The everyday rows are taken IN TURN: the first topic the pack has of each row (basic concepts, food, family, the
    body, the house, time, numbers, colours, travel, work, ...), then the second of each, and so on -- so the first
    ten are the owner's ten, not thirteen of ARASAAC's "core vocabulary" or every kind of food before the family."""
    commonness = commonness or {}

    def common(t):
        v = commonness.get(t)
        return float("inf") if v is None else v

    def name(r):
        return folded(r.get("name") or r["topic"])
    groups = {0: [], 1: [], 2: [], 3: []}
    for r in rows:
        groups[group_of(r["topic"])].append(r)
    by_row = {}
    for r in groups[0]:
        i, j = everyday_place(r["topic"])
        by_row.setdefault(i, []).append(((j, common(r["topic"]), name(r)), r))
    turn = []
    for i, got in by_row.items():
        for pos, (_k, r) in enumerate(sorted(got, key=lambda x: x[0])):
            turn.append(((pos, i), r))
    out = [r for _k, r in sorted(turn, key=lambda x: x[0])]
    out += sorted(groups[1], key=name)
    out += sorted(groups[2], key=lambda r: (common(r["topic"]), name(r)))
    out += sorted(groups[3], key=lambda r: (common(r["topic"]), name(r)))
    return out
