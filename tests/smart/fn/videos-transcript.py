# SPDX-License-Identifier: GPL-3.0-or-later
"""THE TRANSCRIPT ON THE ADD PAGE: the panel read and written back (youtube/lib/check_annotations.py), an automatic
transcript cut into sentences (youtube/lib/tidy.py), and the one door the editor has.

What a dictionary says of a word is given here (VERBS), so the cut is the same whatever is installed on this computer."""
import re

import check_annotations as CA
import chunker
import languages
import lookup
import tidy
import ytpages
from fn import ROOT, test

PANEL = "0:08\nCiao a tutti\n0:15\n2 minuti e 3 secondi\nOggi andiamo al mercato\nCapitolo 2: Al mercato\n1:02:03\nVa bene, ne prendo tre\n"
# a real automatic transcript as YouTube gives one: no stops, a sentence across three captions and two sentences inside one
AUTO = """0:02\nاین\n0:04\nزال است من سارا هستم زال سارا این\n0:13\nسامرا\n0:18\nهستم این سامرا\n0:37\nاین همسر\n0:40\nسام است همسر\n0:48
همسر سام همسر سام\n0:52\nباردار است\n0:56\nباردار\n0:59\nباردار یعنی چه\n1:09\nاو یک دو نه نه نه یک یک\n1:15\nبچه بچه\n1:18
دارد در شکم شکم شکم شکم شکم همسر در سام\n1:32\nشکم دارد در شکم او یک بچه است اه آیا در\n1:44\nشکم او غذا است\n"""
VERBS = {"است": "AUX", "هستم": "AUX", "دارد": "VERB"}


def read(text, lang="it"):
    return CA.parse_transcript_text(text, lang)


def texts(caps):
    return [c["text"] for c in caps]


def dictionary(*langs):
    lookup.available = lambda code: code in langs
    chunker.word_class = lambda w, _lang: VERBS.get(w, "NOUN")


@test("the panel read and written back")
def _(t):
    caps = read(PANEL)
    t.eq([(c["start"], c["text"], c["chapter"]) for c in caps],
         [(8, "Ciao a tutti", None), (15, "Oggi andiamo al mercato", None), (3723, "Va bene, ne prendo tre", "Al mercato")],
         "YouTube's panel: each caption, its chapter, and not the line that says how long in words")
    once = CA.transcript_text(caps)
    t.eq((read(once), CA.transcript_text(read(once))), (caps, once), "written back and read again it is the same, however often")
    t.eq(CA.transcript_text([{"start": 8, "text": "Ciao", "chapter": None}, {"start": 3723, "text": "A dopo", "chapter": "Fine"}]),
         "0:08\nCiao\nChapter 1: Fine\n1:02:03\nA dopo\n", "what is written")
    t.eq((CA.transcript_text([]), CA.transcript_text([{"start": 1, "text": "  ", "chapter": None}, {"start": 2, "text": "Ciao", "chapter": None}])),
         ("", "0:02\nCiao\n"), "a caption without words is no caption")
    two = read("0:05\nOggi andiamo\nal mercato\n")
    t.eq((texts(two), CA.transcript_text(two)), (["Oggi andiamo al mercato"], "0:05\nOggi andiamo al mercato\n"), "a caption on two lines becomes one")
    fa = read("0:00\nWelcome to the lesson\n0:09\nسلام دوستان\n", "fa")
    t.eq(([c["plain"] for c in fa], read(CA.transcript_text(fa), "fa") == fa), ([True, False], True), "a caption in another script is told by its letters, which no line says")
    srt = "1\n00:00:01,000 --> 00:00:03,500\nHello there\n\n2\n00:00:04,250 --> 00:00:06,000\nSecond line\n"
    t.eq([(c["start"], c["text"]) for c in read(ytpages.as_transcript(srt), "en")], [(1, "Hello there"), (4.25, "Second line")], "a subtitle file comes in by the same door, its fractions kept")


@test("how a time is written")
def _(t):
    t.eq([CA.stamp_of(x) for x in (0, 8, 59, 60, 61, 3599, 3600, 3723, -3)], ["0:00", "0:08", "0:59", "1:00", "1:01", "59:59", "1:00:00", "1:02:03", "0:00"],
         "minutes and seconds, hours when there are any, and never before the video")
    frac = {8.4: "0:08.4", 8.45: "0:08.45", 8.125: "0:08.125", 3723.5: "1:02:03.5", 8.0: "0:08", 8.9999: "0:09"}
    t.eq([CA.stamp_of(x) for x in frac], list(frac.values()), "a fraction only where there is one")
    t.eq([m and CA.to_seconds(m) for m in map(CA.TIMESTAMP.match, list(frac.values()) + ["0:08,4"])], [8.4, 8.45, 8.125, 3723.5, 8, 9, 8.4], "and is read back, with a comma too")
    t.eq([x for x in ("0:08.", "0:08.1234", "8", "0:8") if CA.TIMESTAMP.match(x)], [], "what is no time is read as words")
    t.eq(CA.transcript_text(read("0:08.4\nCiao\n0:15\nA dopo\n")), "0:08.4\nCiao\n0:15\nA dopo\n", "a caption moved by a tenth keeps it")


@test("an automatic transcript cut into sentences")
def _(t):
    dictionary("fa", "en", "ja")
    caps = read(AUTO, "fa")
    out, notes = tidy.tidy(caps, "fa")
    got = texts(out)
    t.eq([x for x in ("این زال است.", "من سارا هستم.", "همسر همسر سام همسر سام باردار است.") if x not in got], [], "it cuts after the verb, across the captions and inside one")
    t.eq([x for x in got if x.endswith("؟")], ["باردار باردار یعنی چه؟", "اه آیا در شکم او غذا است؟"], "a question has a question mark, and nothing else has")
    t.eq((notes, 5 < len(out) < 15), (["15 captions became %d" % len(out)], True), "and says how many there are now")
    bare = [w.strip(".؟") for x in got for w in x.split()]
    t.eq(bare, AUTO.replace("\n", " ").split() and [w for c in caps for w in c["text"].split()], "not one word is changed, added or moved")
    at = [c["start"] for c in out]
    t.eq((at == sorted(set(at)), at[0], [x for x in at if round(x, 1) != x]), (True, 2, []), "the times go forward, from the first word, in tenths")
    t.eq([(c["start"], c["text"]) for c in tidy.tidy(out, "fa")[0]], [(c["start"], c["text"]) for c in out], "tidied again it is the same")
    t.eq(texts(tidy.tidy(read("0:00\n[گریان]\n0:02\nاین زال است\n", "fa"), "fa")[0]), ["[گریان]", "این زال است."], "a sound nobody said stays alone, without a stop")
    out = tidy.tidy(read("0:00\nhello everyone and welcome back. today\n0:06\nwe are going to the market. what\n0:11\nshould we buy? some apples maybe.\n", "en"), "en")[0]
    t.eq(texts(out), ["hello everyone and welcome back.", "today we are going to the market.", "what should we buy?", "some apples maybe."], "where the stops are printed it cuts at them, and nowhere else")
    out = tidy.tidy(read("0:02\nこんにちは、みなさん。今日は\n0:07\n天気がいいですね。\n", "ja"), "ja")[0]
    t.eq(texts(out), ["こんにちは、みなさん。", "今日は天気がいいですね。"], "without spaces between the words too")


@test("a language whose dictionary is not here")
def _(t):
    dictionary()
    caps = read(AUTO, "fa")
    for code in languages.CODES:
        out, notes = tidy.tidy(caps, code)
        t.eq((tidy.can_tidy(code), out == caps, "dictionary" in tidy.why_not(code), notes), (False, True, True, [tidy.why_not(code)]),
             "%s: nothing is cut, and it is said that the dictionary is missing" % code)
    dictionary(*languages.CODES)
    t.eq([c for c in languages.CODES if not tidy.can_tidy(c)], [], "with its dictionary every language has it")


@test("the editor's door")
def _(t):
    door = t.door()
    dictionary("fa")

    def post(**body):
        r = door.post("/youtube/api/transcript", body)
        return r.status, r.json
    code, j = post(transcript=PANEL, lang="it")
    t.eq((code, [c["start"] for c in j["captions"]], j["text"], j["can_tidy"], bool(j["why"]), j["notes"]), (200, [8, 15, 3723], CA.transcript_text(read(PANEL)), False, True, []),
         "a panel is read, and it is said whether it can be cut into sentences")
    caps = j["captions"]
    caps[0]["text"], caps[1]["start"], caps[1]["text"] = "  ", 17, "Oggi andiamo al mercato insieme"
    code, j = post(captions=caps, lang="it")
    t.eq((code, "0:17\nOggi andiamo al mercato insieme\n" in j.get("text", ""), [c["start"] for c in j.get("captions", [])]), (200, True, [17, 3723]), "the captions edited come back as a panel, an emptied one left out")
    code, j = post(transcript=AUTO, lang="fa", tidy=True)
    t.eq((code, "captions became" in " ".join(j["notes"]), "این زال است." in j["text"], j["captions"] == read(j["text"], "fa")), (200, True, True, True), "cut into sentences through the same door")
    t.has(" ".join(post(transcript=PANEL, lang="it", tidy=True)[1]["notes"]), "dictionary", "asked for where there is no dictionary, it says so")
    for body, said, what in (({"transcript": "no stamps here at all", "lang": "it"}, "no captions found", "a text without times"),
                             ({"transcript": 7, "lang": "it"}, "transcript must be text", "a transcript that is no text"), ({"captions": {"a": 1}, "lang": "it"}, "captions must be a list", "captions that are no list"),
                             ({"captions": [{"start": "x", "text": "a"}], "lang": "it"}, "start must be a number", "a start that is no number"),
                             ({"captions": [{"start": 1, "text": 7}], "lang": "it"}, "text must be text", "a caption that is no text"),
                             ({"captions": [{"start": 1, "text": "a", "chapter": 7}], "lang": "it"}, "chapter must be text", "a chapter that is no text"),
                             ({"transcript": PANEL, "lang": "klingon"}, "klingon", "a language nobody teaches")):
        code, j = post(**body)
        t.eq((code, j["ok"], said in j["error"]), (400, False, True), "refused in words: " + what)


@test("the add page is whole")
def _(t):
    door = t.door()
    page = door.get("/youtube/add/")
    files = sorted(set(re.findall(r'(?:src|href)="(/[^"?]+\.(?:js|css))', page.text)))
    t.eq((page.status, [f for f in files if not (door.serve.static_ok(f) and (ROOT / f[1:]).is_file() or door.get(f).status == 200)]), (200, []), "every script and style the add page names is there")
    t.eq([f for f in ("subedit.js", "subedit.css", "addstt.js", "addstt.css", "tabcapture.js") if "/youtube/lib/" + f not in files], [], "the editor's and speech to text's among them")


@test("the prompt that asks a chatbot for the same")
def _(t):
    door = t.door()
    dictionary()
    for lang in ("fa", "it", "ja"):
        r = door.post("/youtube/api/transcript", {"transcript": AUTO, "lang": lang, "prompt": True})
        p = r.json["prompt"]
        t.eq((r.status, [x for x in (languages.get(lang).name, "one caption per SENTENCE", "KEEP THE WORDS", "0:04\nزال است من سارا هستم زال سارا این") if x not in p], "captions" in r.json),
             (200, [], False), "%s: the prompt names the language, the rule, and has the transcript as it is; no dictionary is needed" % lang)
