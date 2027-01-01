# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT IS ONE IS NOT PARTED (lib/chunker.py wholes, never_ends): an expression, a name, a title and its name, in the phrases of a book,
in the sentences of one (lib/draft.py), in the lines of a transcript (youtube/lib/tidy.py) and in what the move card says (reflow.splits).
And the names of the transcript check (lib/asrdictionary.py).  Each dictionary is of this test's own: a few words."""
import json
import os

import asrdictionary
import chunker
import draft
import languages
import lookup
import reflow
import tidy
from fn import test

E = {
    "es": [("de vez en cuando", "adv", "now and then"), ("de", "prep", "of"), ("vez", "noun", "time"), ("en", "prep", "in"), ("cuando", "conj", "when"),
           ("nosotros", "pron", "we"), ("salimos", "verb", "we go out"), ("con", "prep", "with"), ("los", "article", "the"), ("amigos", "noun", "friends"),
           ("por", "prep", "by"), ("el", "article", "the"), ("parque", "noun", "park"), ("porque", "conj", "because"), ("nos", "pron", "us"),
           ("gusta", "verb", "it pleases"), ("mucho", "adv", "much"), ("caminar", "verb", "to walk"), ("hoy", "adv", "today"), ("mercado", "noun", "market")],
    "en": [("look at", "verb", "to watch"), ("look", "verb", "to see"), ("at", "prep", "at"), ("the", "article", "the"), ("other", "adj", "other"),
           ("girls", "noun", "girls"), ("they", "pron", "they"), ("traffic light", "noun", "a signal"), ("traffic", "noun", "cars"), ("light", "noun", "lamp"),
           ("old", "adj", "old"), ("near", "prep", "near"), ("waits", "verb", "waits"), ("man", "noun", "man"), ("an", "article", "a"), ("station", "noun", "station")],
    "hi": [("के लिए", "postp", "for"), ("के", "postp", "of"), ("लिए", "verb", "taken"), ("भारत", "name", "India"), ("टॉम", "noun", "x"), ("रवाना", "adj", "departed"),
           ("हुआ", "verb", "became"), ("अगले", "adj", "next"), ("शुक्रवार", "noun", "Friday")],
    "ar": [("غرفة نوم", "noun", "bedroom"), ("غرفة", "noun", "room"), ("نوم", "noun", "sleep"), ("كانت", "verb", "was"), ("زيري", "noun", "x"), ("تلمع", "verb", "shines"),
           ("كبيرة", "adj", "big"), ("جدا", "adv", "very")],
    "zh": [("图书馆", "noun", "library"), ("我", "pron", "I"), ("去", "verb", "go"), ("了", "particle", "done"), ("昨天", "noun", "yesterday"), ("书", "noun", "book")],
    "it": [("la", "article", "the"), ("nonna", "noun", "grandmother"), ("vive", "verb", "lives"), ("a", "prep", "at"), ("ama", "verb", "loves"), ("il", "article", "the"),
           ("pane", "noun", "bread"), ("e", "conj", "and"), ("vino", "noun", "wine"), ("di", "prep", "of"), ("oggi", "adv", "today"), ("parla", "verb", "speaks"), ("con", "prep", "with")],
}


def dictionaries(t, *codes):
    lookup.DICT_DIR = str(t.tmp)
    lookup._CONNS.map = {}
    chunker._LEX.clear() if hasattr(chunker, "_LEX") else None
    for code in codes:
        c = lookup.create(lookup.path_for(code))
        for n, (head, pos, sense) in enumerate(E[code], 1):
            c.execute("INSERT INTO entry (id, headword, pos, sense) VALUES (?,?,?,?)", (n, head, pos, sense))
            c.execute("INSERT INTO form (form, entry_id) VALUES (?,?)", (head, n))
        c.executemany("INSERT INTO meta VALUES (?,?)", (("licence", "CC0"), ("built", "2026-01-01"), ("source", "a test dictionary")))
        c.commit()
        c.close()


def said(text, code, **k):
    return [w["said"] for w in chunker.wholes(text, code, **k)]


def captions(words, per, sep=" "):
    return [{"start": 3.0 * (i // per), "text": sep.join(words[i:i + per])} for i in range(0, len(words), per)]


@test("what is one, by the dictionary alone")
def _(t):
    dictionaries(t, "es", "en", "hi", "ar", "zh")
    t.eq(said("nosotros salimos de vez en cuando con amigos", "es"), ["de vez en cuando"], "an expression of four words")
    t.eq(said("They look at the other girls.", "en"), [], "a verb and a preposition with a noun after them are two things")
    t.eq(said("salimos con Ana Belén hoy", "es", names=["Ana Belén"]), ["Ana Belén"], "a name of the book's or the video's own list")
    t.eq(said("أطفالهم في غرفة نوم كبيرة", "ar"), ["غرفة نوم"], "Arabic too")
    t.ok("图书馆" in said("我昨天去了图书馆", "zh"), "a word, where no spaces are written")
    t.eq(said("nosotros salimos de vez en cuando", "de"), [], "with no dictionary nothing is said")


@test("the names a new text repeats")
def _(t):
    own = chunker.own_names
    two = ["ieri sera la nonna di Skura Zirani ha parlato a lungo di queste cose.", "Oggi la nonna vede Skura Zirani, e Tom ride con loro sotto il portico.", "Tom Rossi vive con loro nella vecchia casa vicino al mare."]
    t.eq(own(two, "it"), ["Skura Zirani"], "two words with a capital that stand together twice inside a sentence are a name; once, or where a sentence opens, they say nothing")
    t.eq([own([x.upper() for x in two], "it"), own(["Ama Il Pane."] * 2, "it"), own(two, "de"), own(["با سارا احمدی رفتم"] * 3, "fa")], [[], [], [], []], "nothing is said of a text that writes capitals everywhere, nor of a language whose nouns have them, nor of a script without any")
    dictionaries(t, "it")
    import draft
    got = draft._cut_all(["la nonna ama il Skura Zirani caro amico", "oggi la nonna vive con bel Skura Zirani caro amico", "la nonna parla oggi con il pane e il vino"], "it", "phrase")
    t.eq([c for cut in got for c in cut if ("Skura" in c) != ("Zirani" in c)], [], "a new book's phrases keep it whole")


@test("phrases without an analyzer")
def _(t):
    dictionaries(t, "es", "en", "hi", "ar")
    cut = lambda s, code: chunker.chunk(s, code, "phrase")
    inside = lambda s, code, one: any(one in c for c in cut(s, code))
    t.ok(inside("nosotros salimos de vez en cuando con los amigos", "es", "de vez en cuando"), "de vez en cuando stays in one phrase", repr(cut("nosotros salimos de vez en cuando con los amigos", "es")))
    t.ok(inside("the man waits near the other old traffic light near the station", "en", "traffic light"), "so does traffic light", repr(cut("the man waits near the other old traffic light near the station", "en")))
    t.eq(cut("टॉम अगले शुक्रवार भारत के लिए रवाना हुआ", "hi")[-2:], ["भारत के लिए", "रवाना हुआ"], "a postposition of two words closes its phrase as one of one word does")
    t.ok(inside("كانت كبيرة جدا غرفة نوم زيري تلمع", "ar", "غرفة نوم"), "Arabic's compounds stay whole", repr(cut("كانت كبيرة جدا غرفة نوم زيري تلمع", "ar")))
    t.eq(cut("an old station look at traffic light near the other old station", "en"), ["an old station", "look at traffic light", "near the other old station"], "where nothing was parted the cut is left as it was")
    t.eq([c for c in cut("they said that Mr. Arthur Brown waits near the station", "en") if c.endswith("Mr.")], [], "a title stays with its name")


@test("a full stop that ends no sentence")
def _(t):
    L = languages.get
    NEXT = {"en": ("Mr.", "Brown"), "it": ("dott.", "Rossi"), "de": ("Dr.", "Müller"), "fr": ("Mme.", "Dupont"), "es": ("Sra.", "García"), "ca": ("Sr.", "Puig"),
            "tr": ("Doç.", "Yılmaz"), "hi": ("डॉ.", "शर्मा"), "ar": ("أ.د.", "أحمد")}
    for code, (a, b) in NEXT.items():
        t.eq(draft.sentences("%s %s X." % (a, b), code), ["%s %s X." % (a, b)], code + ": a book's sentence does not end after " + a)
        t.ok(chunker.never_ends(a, b, L(code)), code + ": nor a video's line")
    t.eq(draft.sentences("Obst, z.B. Birnen. Siehe Nr. 12. Ende.", "de"), ["Obst, z.B. Birnen.", "Siehe Nr. 12.", "Ende."], "an abbreviation with something always after it, and one of a number")
    t.eq((draft.sentences("I said no. 5 people left.", "en"), draft.sentences("I said no. Then we left.", "en")), (["I said no. 5 people left."], ["I said no.", "Then we left."]), "«no.» is a number's only before one")
    t.eq((draft.sentences("It hums at 50 Hz. The end.", "en"), draft.sentences("Burada Hz. İsa var.", "tr")), (["It hums at 50 Hz.", "The end."], ["Burada Hz. İsa var."]), "each language has its own words")
    t.eq(draft.sentences("Mr. Brown came. Sra. García left."), ["Mr. Brown came.", "Sra. García left."], "a text whose language nobody says has them all")
    t.eq((chunker.never_ends("mr.", "brown", L("en")), chunker.never_ends("ing.", "and", L("en")), chunker.never_ends("Mr...", "Brown", L("en"))), (True, False, False), "a transcript all in small letters; a word that is none; three dots")


@test("the lines of a transcript")
def _(t):
    dictionaries(t, "es", "en", "zh")
    lines = lambda words, per, code, **k: [c["text"].rstrip(".。") for c in tidy.tidy(captions(words, per, "" if code == "zh" else " "), code, **k)[0]]
    es = "nosotros salimos con los amigos por el parque porque nos gusta mucho caminar de vez en cuando hoy el mercado".split()
    got = lines(es, 15, "es")                                  # the first caption ends after «vez»
    t.eq([x for x in got if "de vez" in x and "de vez en cuando" not in x], [], "no line ends inside «de vez en cuando», where the caption did")
    t.eq(" ".join(got).split(), es, "every word is there, in its order")
    en = "today i met mr.|brown near the station. the end.".split("|")
    t.eq([c["text"] for c in tidy.tidy([{"start": 0, "text": en[0]}, {"start": 3, "text": en[1]}], "en")[0]], ["today i met mr. brown near the station.", "the end."], "nor after «mr.», though the next word is the next caption's")
    timed = [{"start": i * .4 + (2 if i > 3 else 0), "end": i * .4 + .3 + (2 if i > 3 else 0), "source": "whisper"} for i in range(6)]
    pause = lambda names: lines("hoy con los Ana Belén salimos".split(), 3, "es", word_times=timed, pause_mode="recording", names=names)
    t.eq((pause(None), pause(["Ana Belén"])), (["hoy con los Ana", "Belén salimos"], ["hoy con los Ana Belén salimos"]), "a pause inside a name of the video's own list ends no line")
    zh = lines(list("我昨天去了我昨天去了我昨天去图书馆了书"), 15, "zh")
    t.eq([x for x in zh if x.endswith(("图", "图书"))], [], "nor inside a word, where no spaces are written")


@test("what a move would part")
def _(t):
    dictionaries(t, "es")
    d = t.tmp / "v"
    d.mkdir()
    ph = lambda *c: [{"fa": x, "tr": "", "voc": "", "en": ""} for x in c]
    segs = [{"start": 1, "text": "salimos de vez en cuando", "chunks": ph("salimos de vez", "en cuando")}, {"start": 5, "text": "con Ana Belén", "chunks": ph("con Ana Belén")}]
    (d / "video.json").write_text(json.dumps({"id": "v", "language": "es", "gloss": "en", "title": "v"}), encoding="utf-8")
    (d / "annotations.json").write_text(json.dumps({"language": "es", "segments": segs}), encoding="utf-8")
    t.eq(reflow.splits(str(d), 0), {"splits": {"0.1": "de vez en cuando", "0.2": "de vez en cuando", "1.0": "de vez en cuando"}}, "the places inside the expression, by phrase and word")
    t.eq(reflow.splits(str(d), 1), {"splits": {}}, "a name nobody listed")
    (d / "glossing.json").write_text(json.dumps({"v": __import__("glossjob").RECORD_V, "names": {"added": ["Ana Belén"]}}), encoding="utf-8")
    t.eq(reflow.splits(str(d), 1), {"splits": {"0.1": "Ana Belén"}}, "and the same one on the video's own list")


def checked(code, lines):
    ev = {"segments": [{"text": s, "words": [{"text": w} for w in s.split()]} for s in lines]}
    asrdictionary.Resolver(code).enrich(ev)
    return ev["dictionary"], {w["text"].strip(".,"): w for s in ev["segments"] for w in s["words"]}


@test("names in the transcript check")
def _(t):
    dictionaries(t, "it")
    n, w = checked("it", ["la nonna vive a Canelli", "oggi la nonna ama Canelli", "parla con Kanelli", "ama il pane e il vvino"])
    t.eq((w["Canelli"]["dictionary_state"], w["Canelli"]["dictionary_miss"]), ("name", False), "a name the dictionary lacks is no possible mistake")
    t.eq((w["Kanelli"]["dictionary_miss"], w["Kanelli"].get("near_name")), (True, "Canelli"), "one written otherwise the other times is still offered, and says which")
    t.eq(w["vvino"]["dictionary_miss"], True, "a word misheard is still listed")
    t.eq((n["name"], n["missing"]), (2, 2), "both are counted")
    real = asrdictionary.Resolver._names
    asrdictionary.Resolver._names = lambda *a: 1 / 0
    try:
        n, w = checked("it", ["la nonna vive a Canelli"])
    finally:
        asrdictionary.Resolver._names = real
    t.eq((n["missing"], w["Canelli"]["dictionary_miss"]), (1, True), "where the names cannot be read, every miss stays one")
