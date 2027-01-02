# SPDX-License-Identifier: GPL-3.0-or-later
"""THE WORDS DOOR'S PAGES AND ROUTES (lib/wordspage.py), asked of Parseh's own handler with no server: what each answers;
the gate (a device not let in is refused a write, one let in studies); the hub's door and its due count; Keep this one
landing in an ordinary deck; the pack's build as a task; the app mode's lists.  What is seen of them: tests/smart/page/words*.mjs."""
from fn import test
import io
import json
import os
from pathlib import Path
import re
import scene
import sys
import threading
import time
from unittest import mock
from unittest.mock import patch
import web
import words_fixture
import wordspage
import writtensource

W = scene.LOADED["words-rules"]
Case, on = W.Case, W.on

ROOT = Path(__file__).resolve().parents[3]

def stamp_written(c, code, gloss):
    """The pair's written file recorded in a stand-in builder's pack (meta has.written), as the real builder records it
    (wordpack, a0.8.7): a pack without it is behind the file that ships with Parseh (wordjobs._written_behind)."""
    st = writtensource.stamp(code, gloss)
    if st:
        has = json.loads(c.execute("SELECT value FROM meta WHERE key = 'has'").fetchone()[0])
        c.execute("UPDATE meta SET value = ? WHERE key = 'has'", (json.dumps(dict(has, written=st)),))
        c.commit()


class Served(Case):
    """Parseh over a tree of the test's own, with an Italian pack made by hand."""
    def setUp(self):
        import decks
        import network
        import serve
        import wordpack
        import wordstore
        self.serve, self.network, self.wordstore, self.wordpack, self.decks = serve, network, wordstore, wordpack, decks
        self.door, self.tmp = self.t.door(), Path(self.t.tmp)
        self.put(patch.object(writtensource, "SHIPPED", str(self.tmp / "written")),        # the packs made by hand have no stamp of the file
                 patch.object(serve, "studio_started", lambda: None))                        # its fonts and its library are not needed here
        web.answers((".", web.REFUSED))
        words_fixture.italian(wordpack.path_for("it", "en")).close()

    def ask(self, method, path, body=None):
        r = self.door.ask(method, path, body)
        try:
            return r.status, r.json, r.headers.get("location") or ""
        except ValueError:
            return r.status, r.body.decode("utf-8", "replace"), r.headers.get("location") or ""

    def post(self, what, **body):
        body.setdefault("code", "it")
        body.setdefault("gloss", "en")
        return self.ask("POST", "/words/api/" + what, body)


@test("the Words door: the pages answer and a pair that is not one is not found")
@on(Served)
def _(t, me):
    st, _b, loc = me.ask("GET", "/words")
    me.look.eq((st, loc), (302, "/words/"))
    st, page, _l = me.ask("GET", "/words/")
    me.look.eq(st, 200)
    me.look.has('data-words-page="door"', page)
    me.look.has("/lib/words.js", page)
    st, page, _l = me.ask("GET", "/words/it-en/")
    me.look.eq(st, 200)
    me.look.has('data-words-page="pair" data-code="it" data-gloss="en"', page)
    me.look.eq(me.ask("GET", "/words/it-en")[2], "/words/it-en/")
    st, page, _l = me.ask("GET", "/words/it-en/study")
    me.look.eq(st, 200)
    # the studio's look and its renderer, as a deck's study page
    for s in ("/studio/static/app.css", "/studio/static/app.js", "/lib/words.js", 'data-words-page="study"',
              'id="btn-origin"'):
        me.look.has(s, page)
    for bad in ("/words/xx-en/", "/words/it-it/", "/words/it-en/nothing", "/words/it-en/word/%ZZ"):
        me.look.eq(me.ask("GET", bad)[0], 404, bad)


@test("the Words door: what follows a download is in the page before what draws it")
@on(Served)
def _(t, me):
    # words.js may draw the moment it runs (the last launch's answer, or a quick one of this one): without lib/tasklist.js
    # there, a pack being fetched was never followed, and the page said "get it here" with the pack here
    for where in ("/words/", "/words/it-en/"):
        body = me.ask("GET", where)[1]
        t.ok(0 < body.find('src="/lib/tasklist.js"') < body.find('src="/lib/words.js"'), where)


@test("the Words door: a word's page says its senses and its sentences and where each came from")
@on(Served)
def _(t, me):
    st, page, _l = me.ask("GET", "/words/it-en/word/cane")
    me.look.eq(st, 200)
    me.look.has("<b>dog</b>", page)
    me.look.eq(page.count('class="wd-sent"'), 4)
    me.look.has('href="https://tatoeba.org/sentences/show/1001"', page)
    me.look.has("through French: &ldquo;Mon frère a un petit chien.&rdquo;", page)
    # a0.8.0 review, point 7: the middle sentence's author, and its language by name
    me.look.has('#2</a> by carla (French)', page)
    me.look.eq(page.count("data-keep-ref="), 4)
    # the a0.8.0 UI review (finding 8): each sentence's button says what it does, and the word's line says
    # what is on now while its button names the change, in the learner's words (never "the bank")
    me.look.eq(page.count(">Copy into a deck…</button>"), 4)
    me.look.lacks("Keep this", page)
    me.look.has("You type this word once you know it a little.", page)
    me.look.has(">Let me choose this word, not type it</button>", page)
    me.look.lacks("bank", re.sub(r"<[^>]+>", "", page).replace("Bank", ""))
    me.look.has(">Ask me to type this word again</button>", wordspage.form1_line("cane", True))
    me.look.has("You choose this word from four, and never type it.", wordspage.form1_line("cane", True))
    me.look.eq(me.ask("GET", "/words/it-en/word/nonesuch")[0], 404)
    # one of the learner's own chunks says whether it came from a book or a video, and where in it
    st, page, _l = me.ask("GET", "/words/it-en/word/topo")
    me.look.has("your own video", page)
    me.look.has("from the video Un video, line 2, chunk 1", page)
    # a0.8.5's look-and-use review: a book's chunk number is not said -- a learner does not know it (the data
    # keeps it); the book's title is
    said = wordspage.origin_html({"kind": "book", "book": "Il libro", "place": "chunk 7495", "source": "own"})
    me.look.has("from the book Il libro", said)
    me.look.lacks("7495", said)
    # THE LIST'S ORDER (a0.8.5, the books-first brief D): his own chunk first, before the collection's sentence
    # (the pack's order puts it second)
    me.look.eq(re.findall(r'class="wd-sent[^"]*" data-ref="([^"]*)"', page), ["chunk:abc123:1.0", "tatoeba:1006-5006"])


@test("the Words door: state says the pack the levels and the settings")
@on(Served)
def _(t, me):
    st, s, _l = me.ask("GET", "/words/api/state?code=it&gloss=en")
    me.look.eq(st, 200)
    me.look.eq(s["pack"]["state"], "current")
    me.look.eq([x["level"] for x in s["levels"]], [1, 2])
    me.look.eq(s["settings"]["new_per_day"], 20)
    me.look.eq(s["not_english"], "")
    st, s, _l = me.ask("GET", "/words/api/state?code=it&gloss=fr")
    me.look.eq(s["pack"]["state"], "missing")
    me.look.has("Glossed in French", s["not_english"])
    # a0.8.0 review, point 8: topics are not lost to another gloss (WordNet's come through the
    # dictionary's English meanings)
    me.look.lacks("WordNet", s["not_english"])
    me.look.has("topics", s["not_english"].partition("work the same")[0])
    me.look.eq(me.ask("GET", "/words/api/state?code=it&gloss=it")[0], 404)


@test("the Words door: a pack glossed through translation tables says so")
@on(Served)
def _(t, me):
    # lane T (C10): an English pack glossed in Italian takes its meanings from the translation tables, and
    # the pair's page no longer says it has no dictionary-led senses
    with mock.patch.object(wordspage, "pack_state", lambda c, g: {"state": "current", "table_senses": True}):
        s = wordspage.state("en", "it")
    me.look.has("translation tables", s["not_english"])
    me.look.lacks("no dictionary-led senses", s["not_english"])
    with mock.patch.object(wordspage, "pack_state", lambda c, g: {"state": "current"}):
        me.look.has("no dictionary-led senses", wordspage.state("en", "it")["not_english"])


@test("the Words door: the pack says which sources and helps it used")
@on(Served)
def _(t, me):
    # a0.8.0 review, point 8: "senses split by translation" was said whatever split them, WordNet
    # and ARASAAC were never named, and an installed source was taken for a used one
    st, s, _l = me.ask("GET", "/words/api/state?code=it&gloss=en")
    has = s["pack"]["has"]
    me.look.has("senses split by translation with the dictionary's help", has)
    me.look.has("topics from WordNet", has)
    me.look.has("sentences through a third language", has)
    me.look.eq([x for x in has if "glossed chunks" in x], [], "own chunks are beside the pack, not in it")
    me.look.lacks("Wiktionary's example sentences", has)       # the table is there, none was used
    me.look.has("ARASAAC's pictograms (through the words' English meanings)", has)
    H = wordspage.helps
    me.look.has("senses split by translation from the sentences alone (the dictionary names its meanings "
                  "in another language)", H({"senses_by": "corpus", "dictionary": True}, "it"))
    me.look.has("senses split by translation from the sentences alone (no dictionary of the language is "
                  "installed)", H({"senses_by": "corpus", "dictionary": False}, "it"))
    me.look.eq(H({"topics_by": {"wiktionary": 3, "wordnet": 9, "arasaac": 2, "shelf": 1}}, "it"), ["topics from Wiktionary's labels, WordNet and ARASAAC"])
    me.look.eq(H({"pivots": True, "used": {"pivots": 0}}, "fa"), [])   # an empty pivot table
    # C8: the basic-concept check, in words for the page
    me.look.eq(wordspage.core_summary(""), None)
    cs = wordspage.core_summary(json.dumps({"list": "the Swadesh list", "concepts": 207, "covered": 150, "seeded": 1,
                                            "levels": 2, "missing": [{"concept": "fish", "word": "pesce",
                                                                      "status": "seeded"}]}))
    me.look.eq((cs["covered"], cs["missing"][0]["said"]), (150, "taught as a word card"))
    # 7.2: how many words were moved up to level 2 for their concept; none said by a pack built before
    me.look.eq(cs["moved"], None)
    me.look.eq(wordspage.core_summary(json.dumps({"concepts": 207, "moved": 48}))["moved"], 48)
    # C10: the translation tables, as senses (en-it) or as confirmation (it-en)
    me.look.has("senses split by translation with Wiktionary's translation tables (812 words glossed by them)", H({"senses_by": "tables+corpus", "table_glosses": 812}, "en"))
    me.look.has("40 translations confirmed by the English dictionary's translation tables", H({"translation_tables": "confirm", "table_confirmed": 40}, "it"))
    # C9: the own list, and the English one word by word
    me.look.eq(H({"pictograms": "fa", "pictograms_through_en": 469}, "fa"), ["ARASAAC's pictograms (the language's own list, and the English one for 469 more words "
                      "through their English meanings)"])
    me.look.eq(H({"pictograms": "en"}, "en"), ["ARASAAC's pictograms"])
    # the sentence lengths the pack chose (A4), in the corpus's own units, and the glossed harder words (A5)
    me.look.eq(H({"helped": 12}, "ja", {"short": 5, "min": 8, "max": 20, "by": "corpus"}), ["sentences of 8 to 20 pieces (5 to 7 when a word has few), the lengths this pair's "
                      "sentences have", "a harder word in 12 sentences, its meaning shown on a tap"])
    me.look.eq(H({}, "ca", {"short": 4, "min": 6, "max": 15, "by": "default"}), ["sentences of 6 to 15 words (4 to 5 when a word has few), Italian's: too few sentences "
                      "to measure their own"])
    me.look.eq(H({}, "tr", {"short": 4, "min": 5, "max": 15, "by": "corpus"}), ["sentences of 5 to 15 words (4 when a word has few), the lengths this pair's sentences have"])
    # a pack built before these counts says what it said
    me.look.eq(H({"examples": True, "topics": True, "pivots": True}, "it"), ["Wiktionary's example sentences", "topics", "sentences through a third language"])


@test("the Words door: next draws the exercise and an answer is written")
@on(Served)
def _(t, me):
    st, r, _l = me.post("next", filter={})
    me.look.eq((st, r["state"]), (200, "ok"))
    me.look.has('<section class="exercise"', r["html"])
    for k in ("accept", "near", "judge_lang", "origin", "post", "preview", "markdown", "footnotes", "word_url"):
        me.look.has(k, r)
    # what the exercise asks, for the study page to say over it (the a0.8.0 UI review, finding 10)
    me.look.has(r["label"], ("Choose the missing word", "Type the missing word", "Choose the meaning",
                               "Type the word", "Type the meaning", "Recall the word", "Recall the meaning",
                               "Type the word for the picture", "Name the picture", "Choose the picture",
                               "Choose the word for the picture", "Build the sentence", "Translate the sentence"))
    st, a, _l = me.post("answer", unit=r["unit"], reps=r["post"]["reps"],
                          outcome=dict(r["post"], result="wrong", typed="x"))
    me.look.eq((st, a["rating"]), (200, "again"))
    # the same answer again is to a word that has moved on
    st, a, _l = me.post("answer", unit=r["unit"], reps=r["post"]["reps"], outcome=dict(r["post"], result="right"))
    me.look.eq((st, a.get("conflict")), (409, "reviewed"))
    st, w, _l = me.ask("GET", "/words/api/word?code=it&gloss=en&key=" + r["unit"].split("|")[0])
    me.look.ok(any(u["answers"] for u in w["units"]))


@test("the Words door: the verdict is the server's judge")
@on(Served)
def _(t, me):
    for typed, want in (("cane", "right"), ("Cane", "right"), ("cana", "typo"), ("cani", "near"), ("gatto", "wrong")):
        st, v, _l = me.ask("POST", "/words/api/judge", {"lang": "it", "accept": ["cane"], "near": ["cani"],
                                                          "typed": typed})
        me.look.eq((st, v["verdict"]), (200, want), typed)
    me.look.eq(me.ask("POST", "/words/api/judge", {"lang": "it", "accept": "cane", "typed": "x"})[0], 400)


@test("the Words door: the judge says right mind the spelling")
@on(Served)
def _(t, me):
    """fixes.md 13 `fold` (a0.8.3): the route returns judge_detail's `spelling` -- right but for an accent -- for the
    page's "Right — mind the spelling"; a plain right answer says false."""
    st, v, _l = me.ask("POST", "/words/api/judge", {"lang": "it", "accept": ["città"], "near": [], "typed": "citta"})
    me.look.eq((st, v["verdict"], v.get("spelling")), (200, "right", True))
    st, v, _l = me.ask("POST", "/words/api/judge", {"lang": "it", "accept": ["città"], "near": [], "typed": "città"})
    me.look.eq((st, v["verdict"], v.get("spelling")), (200, "right", False))


@test("the Words door: the judge takes every answer an exercise holds")
@on(Served)
def _(t, me):
    """a0.8.3, after the second measurement of the Words fixes: a typed word card holds every form and synonym of
    its word in `accept` (fixes.md 12 (A)), often more than the 50 the door took, so the card could not be marked.
    126 accepted and 300 near are marked now; the door's bound is wordgen's (JUDGE_MAX_*), the same make() keeps
    to, and a request past it is still refused -- by count, by bytes, and a typed answer too long."""
    import wordgen
    accept = ["cane"] + ["cane%d" % i for i in range(125)]
    near = ["cani%d" % i for i in range(300)]
    for typed, want in (("cane124", "right"), ("cani299", "near"), ("gatto", "wrong")):
        st, v, _l = me.ask("POST", "/words/api/judge", {"lang": "it", "accept": accept, "near": near,
                                                          "typed": typed})
        me.look.eq((st, v.get("verdict")), (200, want), typed)            # a0.8.3 as merged: 400
    n = wordgen.JUDGE_MAX_ANSWERS
    st, v, _l = me.ask("POST", "/words/api/judge", {"lang": "it", "accept": ["cane"] + ["c%d" % i for i in range(n - 1)],
                                                      "near": [], "typed": "c%d" % (n - 2)})
    me.look.eq((st, v.get("verdict")), (200, "right"))                    # at the bound: taken
    for accept, near, typed in (
            (["cane"] + ["c%d" % i for i in range(n)], [], "cane"),             # one answer more
            (["cane"], ["c%d" % i for i in range(n)], "cane"),                  # counted with `near`
            (["cane", "x" * wordgen.JUDGE_MAX_BYTES], [], "cane"),              # past the bytes
            (["cane"], [], "c" * (wordgen.JUDGE_MAX_TYPED + 1))):               # typed too long
        st, v, _l = me.ask("POST", "/words/api/judge", {"lang": "it", "accept": accept, "near": near, "typed": typed})
        me.look.eq(st, 400, (len(accept), len(near), len(typed)))


@test("the Words door: recall looks for every form an exercise holds")
@on(Served)
def _(t, me):
    """The same bound for recall's door: a Turkish verb has up to 941 forms in a measured pack, and the door read the
    first 200 of the list (the longest first), so a short form typed was "not in what you wrote"."""
    import wordgen
    forms = ["parola%03d" % i for i in range(600)] + ["cane"]
    st, v, _l = me.post("found", forms=forms, typed="il cane dorme")
    me.look.eq((st, v.get("found")), (200, "cane"))                       # a0.8.3 as merged: None
    me.look.ok(len(forms) <= wordgen.JUDGE_MAX_ANSWERS)


@test("the Words door: a word added by hand and added again")
@on(Served)
def _(t, me):
    st, r, _l = me.post("add", text="uva")
    me.look.eq(st, 200)
    me.look.eq(r["found"][0]["head"], "uva")
    st, r, _l = me.post("add-confirm", word="uva", meaning="grapes", sentence="")
    me.look.eq(r["state"], "added")
    st, r, _l = me.post("add-confirm", word="uva", meaning="grapes")
    me.look.eq(r["state"], "already")
    st, r, _l = me.post("add", text="uva")
    me.look.ok(r["found"][0]["studying"])


@test("the Words door: bad sentence is blocked and settings are checked")
@on(Served)
def _(t, me):
    st, r, _l = me.post("block", ref="tatoeba:1001-5001", src="Il cane dorme")
    me.look.eq((st, r["state"]), (200, "ok"))
    me.look.has("tatoeba:1001-5001", me.wordstore.blocked("it", "en"))
    st, r, _l = me.post("settings", changes={"cards": "flip"})
    me.look.eq((st, r["settings"]["cards"]), (200, "flip"))
    st, r, _l = me.post("settings", changes={"cards": "sideways"})
    me.look.eq(st, 400)
    me.look.has("cards must be one of", r["error"])
    me.post("settings", changes={"cards": None})


@test("the Words door: keep this one lands in an ordinary deck with its origin")
@on(Served)
def _(t, me):
    st, r, _l = me.post("keep", unit="gatto", ref="tatoeba:1005-5005")
    me.look.eq((st, r["state"]), (200, "kept"), r)
    me.look.eq(r["deck"]["name"], "Words · Italian")
    deck = [d for d in me.decks.list_decks(lang="it") if d["name"] == "Words · Italian"]
    me.look.eq(len(deck), 1)
    items = me.decks.list_items(deck[0]["folder"], deck[0]["slug"])
    items = items.get("items", items) if isinstance(items, dict) else items
    me.look.has("Tatoeba #1005 by ann", json.dumps(items, ensure_ascii=False))
    # kept again: found in the same deck, not a second one
    st, r, _l = me.post("keep", unit="gatto", ref="tatoeba:1005-5005")
    me.look.eq(r["state"], "already")
    st, d, _l = me.ask("GET", "/words/api/decks?code=it&gloss=en")
    me.look.eq([x["name"] for x in d["decks"]], ["Words · Italian"])
    me.look.eq(me.post("keep", unit="gatto", ref="tatoeba:9-9")[0], 404)


@test("the Words door: keep copies the pictures that exist and credits only those")
@on(Served)
def _(t, me):
    # lane E: a kept exercise's footnote credited a pictogram whose picture was not on the disk
    md = (":::exercise fill-blanks\nprompt: Complete the sentence. The dog sleeps.[^o][^p]\n"
          "image: images/arasaac-2317.png\ntext: [Il [[w]] dorme.]{tl}\n- [w] [cane]{tl}\n"
          "- [ ] [gatto]{tl}\n:::")
    notes = ("[^o]: A sentence and its translation. Tatoeba #1 by ann; CC BY 2.0 FR.\n"
             "[^p]: Pictogram 2317. Pictograms author: Sergio Palao. Origin: ARASAAC.")
    st, r, _l = me.post("keep", markdown=md, footnotes=notes)
    me.look.eq((st, r["state"]), (200, "kept"), r)
    got = json.dumps(me.decks.list_items(r["deck"]["folder"], r["deck"]["slug"]), ensure_ascii=False)
    me.look.lacks("arasaac-2317", got)
    me.look.lacks("Pictogram", got)
    me.look.lacks("[^p]", got)
    me.look.has("Tatoeba #1 by ann", got)
    # where the picture is here, it is copied and credited
    import getarasaac
    pics = Path(getarasaac.ARASAAC_DIR) / "pictograms"
    pics.mkdir(parents=True, exist_ok=True)
    (pics / "2317.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    st, r, _l = me.post("keep", markdown=md.replace("dorme", "dorme sempre"), footnotes=notes)
    me.look.eq(r["state"], "kept", r)
    got = json.dumps(me.decks.list_items(r["deck"]["folder"], r["deck"]["slug"]), ensure_ascii=False)
    me.look.has("images/arasaac-2317.png", got)
    me.look.has("Pictogram 2317. Pictograms author", got)
    # an exercise that IS its pictures cannot be kept without them
    choice = (":::exercise single-choice\nprompt: Which picture is [cane]{tl}?[^o][^p]\n"
              "- [x] ![picture 1](images/arasaac-2317.png)\n- [ ] ![picture 2](images/arasaac-2400.png)\n:::")
    st, r, _l = me.post("keep", markdown=choice, footnotes=notes)
    me.look.eq(st, 409)
    me.look.has("not on this computer", r["error"])


@test("the Words door: a computer without sentences asks no other computer to build a pack")
@on(Served)
def _(t, me):
    # a0.8.0, workstream 6: the job "words-pack" and its sheet ("Build it on another computer") are gone.  Since
    # a0.8.2 a computer takes a pack another computer already built, as a device does (tests/test_sync_packs.py):
    # its state lists the offers -- none here, no partner -- and a tap for a computer that offered none is refused
    st, s, _l = me.ask("GET", "/words/api/state?code=de&gloss=en")
    me.look.eq((s["pack"]["state"], s["corpus"]["installed"], s["device"]), ("missing", False, False))
    me.look.lacks("job", s)
    me.look.eq(s["offers"], [])
    me.look.eq(me.ask("GET", "/words/api/from?code=de&gloss=en")[0], 404)
    me.look.eq(me.post("pack-ask", code="de")[0], 404)
    st, r, _l = me.post("pack-get", code="de", **{"from": "0" * 32})
    me.look.eq(st, 409, r)
    me.look.has("has not offered this pack", r["error"])


@test("the Words door: the build runs as a task and says how far it has got")
@on(Served)
def _(t, me):
    import corpus
    c = corpus.create(corpus.path_for("ja", "en"))
    c.close()
    steps = threading.Event()
    # the build never outlives its test: one held past the class's end finished with the patches gone and
    # wrote its job into the checkout's config/tasks
    me.after(steps.set)

    def build(code, gloss, say=print, progress=None, cancel=None):
        say("Reading the sentences")
        # as the real builder reports it (download.Meter): done, total and the phase -- a page that took two
        # arguments failed every real build at its first tick (a0.8.0 lane G)
        progress(1, 2, None)
        steps.wait(10)
        path = me.wordpack.path_for(code, gloss)
        c = words_fixture.japanese(path)
        stamp_written(c, code, gloss)
        c.close()
        return path
    with patch.object(me.wordpack, "build", build, create=True):
        st, r, _l = me.post("build", code="ja")
        me.look.eq(st, 200)
        # asked again while it runs: the same task
        me.look.eq(me.post("build", code="ja")[1]["task"], r["task"])
        # the job starts before the builder speaks (it first looks for what it lacks): wait for its line
        for _ in range(100):
            st, b, _l = me.ask("GET", "/words/api/build?code=ja&gloss=en")
            if b["build"]["line"] == "Reading the sentences" and b["build"]["total"] == 2:
                break
            time.sleep(0.05)
        me.look.eq((b["build"]["state"], b["build"]["line"], b["build"]["total"]), ("running", "Reading the sentences", 2))
        steps.set()
        for _ in range(100):
            b = me.ask("GET", "/words/api/build?code=ja&gloss=en")[1]
            if b["build"]["state"] != "running":
                break
            time.sleep(0.05)
        me.look.eq((b["build"]["state"], b["pack"]["state"]), ("done", "current"))
        # the pair is thin and has no dictionary: the build asked for it first and went on without it
        # a pair with no sentences is told to get them first
        st, r, _l = me.post("build", code="de")
        me.look.eq(st, 409)
        me.look.has("Get the sentences first", r["error"])
    # and a Parseh without the builder (another lane's) says so, not a traceback
    with patch.object(me.wordpack, "build", None, create=True):
        st, r, _l = me.post("build", code="ja")
        me.look.eq(st, 501)
        me.look.has("cannot build a practice pack", r["error"])


@test("the Words door: a corpus fetched again rebuilds its pack as a task of its own")
@on(Served)
def _(t, me):
    # lane K: the spec's "A rebuild of the corpus rebuilds the pack" -- through the reading help's own job
    # (serve._reading_work, which a Get, a Rebuild, a queue's step and a resume all run)
    import corpus
    import types
    ser = me.serve
    words_fixture.persian(me.wordpack.path_for("fa", "en")).close()

    def fetch(code, gloss="en", keep=False, say=print, progress=None, cancel=None):
        c = corpus.create(corpus.path_for(code, gloss))
        c.execute("INSERT OR REPLACE INTO meta VALUES ('built', '2026-12-09')")
        c.commit()
        c.close()
    fake = types.SimpleNamespace(build=fetch)
    go = threading.Event()
    built = []

    def build(code, gloss, say=print, progress=None, cancel=None):
        say("Reading the sentences")
        progress(1, 2, None)
        go.wait(10)
        built.append((code, gloss))
        if code == "fa" and len(built) > 1:
            raise RuntimeError("the builder failed")      # the second time: a failed build keeps the old pack
        path = me.wordpack.path_for(code, gloss)
        c = words_fixture.persian(path)
        # stamped with the corpus it was made from, as the real builder stamps it
        c.execute("INSERT OR REPLACE INTO meta VALUES ('corpus_built', ?)", (corpus.about(code, gloss)["built"],))
        c.commit()
        stamp_written(c, code, gloss)
        c.close()
        return path

    def corpus_job(key):
        state = {"running": True, "say": "", "error": "", "started": time.time()}
        ser._reading_work("corpus", key, state, threading.Event())
        return state

    def wait_done():
        for _ in range(200):
            b = me.ask("GET", "/words/api/build?code=fa&gloss=en")[1]
            if b["build"] and b["build"]["state"] not in ("running", "waiting"):
                return b
            time.sleep(0.05)
        me.look.fail("the pack's build never ended")
    with patch.object(ser, "_reading_module", lambda kind: fake), \
            patch.object(me.wordpack, "build", build, create=True):
        st = corpus_job("fa-en")
        me.look.eq((st["say"], st["error"], st["running"]), ("done", "", False), st)
        me.look.ok(st.get("pack_task"), "the pack's build follows the corpus's job: %r" % st)
        # a task like any build: on the pair's page, with its line and its progress, and on the activity list
        for _ in range(100):
            b = me.ask("GET", "/words/api/build?code=fa&gloss=en")[1]
            if b["build"] and b["build"]["total"]:
                break
            time.sleep(0.05)
        me.look.eq((b["build"]["id"], b["build"]["state"], b["build"]["total"]), (st["pack_task"], "running", 2))
        me.look.has(st["pack_task"], [t["id"] for t in __import__("tasks").live()])
        go.set()
        b = wait_done()
        me.look.eq((b["build"]["state"], b["pack"]["state"]), ("done", "current"))
        me.look.eq(built, [("fa", "en")])
        # a pair with sentences and no pack: nothing is built behind the learner's back
        st = corpus_job("es-en")
        me.look.eq((st["error"], st.get("pack_task")), ("", None))
        # the build fails: the corpus's job still ended well, and the old pack is what is there
        kept = Path(me.wordpack.path_for("fa", "en")).read_bytes()
        st = corpus_job("fa-en")
        me.look.eq(st["error"], "")
        b = wait_done()
        me.look.eq(b["build"]["state"], "failed")
        me.look.eq(Path(me.wordpack.path_for("fa", "en")).read_bytes(), kept)
        # and whatever the pack's side throws, the corpus's job is not failed by it
        with patch.object(__import__("wordspage"), "rebuild_after_corpus",
                          lambda c, g: (_ for _ in ()).throw(RuntimeError("no"))), patch.object(sys, "stderr", io.StringIO()):
            st = corpus_job("fa-en")
        me.look.eq((st["say"], st["error"], st.get("pack_task")), ("done", "", None))


@test("the Words door: a device still gets sentences for the reading help and builds nothing")
@on(Served)
def _(t, me):
    # S1 6.1: "A device still gets sentences for the reading help as before; it makes no pack from them."  The
    # reading help's own route (what the device's Settings -> Reading help posts), in the app mode: the
    # sentences are fetched and kept, the corpus's job ends well, and no build follows -- though the pair has
    # a pack (one a computer sent) that a computer would build again after new sentences.
    import corpus
    import syncpacks
    import types
    ser = me.serve
    built = []

    def fetch(code, gloss="en", keep=False, say=print, progress=None, cancel=None):
        c = corpus.create(corpus.path_for(code, gloss))
        c.execute("INSERT OR REPLACE INTO meta VALUES ('built', '2026-12-10')")
        c.commit()
        c.close()
    path = corpus.path_for("it", "en")
    me.after(lambda: os.path.exists(path) and os.unlink(path))
    pack = Path(me.wordpack.path_for("it", "en")).read_bytes()
    with patch.object(syncpacks, "is_device", lambda: True), \
            patch.object(ser, "_reading_module", lambda kind: types.SimpleNamespace(build=fetch)), \
            patch.object(me.wordpack, "build", lambda *a, **k: built.append(a), create=True):
        me.look.ok(me.ask("GET", "/words/api/state?code=it&gloss=en")[1]["device"])
        st, r, _l = me.ask("POST", "/lookup/api/getcorpus", {"code": "it", "gloss": "en"})
        me.look.eq((st, r.get("ok")), (200, True), r)
        for _ in range(200):
            job = ser.reading_job("corpus", "it-en") or {}
            if not job.get("running"):
                break
            time.sleep(0.05)
        me.look.eq((job.get("running"), job.get("error"), job.get("say")), (False, "", "done"), job)
        t.ok(corpus.available("it", "en"), "the sentences are here, for the reading help")
        t.eq(job.get("pack_task"), None, "and no build follows them on a device")
        b = me.ask("GET", "/words/api/build?code=it&gloss=en")[1]
        me.look.eq(b["build"], None, b)
    t.eq(built, [], "nothing was built")
    t.eq(Path(me.wordpack.path_for("it", "en")).read_bytes(), pack, "the pack here is as it came")


@test("the Words door: a device says its paired computers and which answer just now")
@on(Served)
def _(t, me):
    # decision 3: a device with no pack shows "Pair a computer" with none paired, and "<computer> does not
    # answer just now" when it is away -- asked after the page is drawn, each computer given a few seconds
    import syncpacks
    import syncpeer
    on, off = "a" * 32, "b" * 32
    parts = [{"id": on, "name": "laptop"}, {"id": off, "name": "office"}, {"id": "c" * 32, "name": "gone",
                                                                           "removed_you": {"at": 1}}]

    def hello(pid, timeout=10.0):
        me.look.ok(timeout <= wordspage.REACH_WAIT)
        if pid == off:
            raise syncpeer.Unreachable("silence")
        return {}
    t.eq(me.ask("GET", "/words/api/reach?code=it&gloss=en")[1]["partners"], [], "a computer asks nobody")
    with patch.object(syncpacks, "is_device", lambda: True), patch.object(syncpeer, "partners", lambda: parts), \
            patch.object(syncpeer, "hello", hello):
        st = me.ask("GET", "/words/api/state?code=de&gloss=en")[1]
        t.eq(st["partners"], [{"id": on, "name": "laptop"}, {"id": off, "name": "office"}], "the computers paired with it, never one that removed it")
        r = me.ask("GET", "/words/api/reach?code=de&gloss=en")[1]
        me.look.eq([(p["name"], p["answers"]) for p in r["partners"]], [("laptop", True), ("office", False)])
    with patch.object(syncpacks, "is_device", lambda: True), patch.object(syncpeer, "partners", lambda: []):
        t.eq(me.ask("GET", "/words/api/state?code=de&gloss=en")[1]["partners"], [], "none paired")


@test("the Words door: the hub on a device says which pack is here or offered")
@on(Served)
def _(t, me):
    # finding 2: a device's hub row says the pack is here, or which paired computer offers one
    import syncpacks
    t.eq("here" in [L for L in me.ask("GET", "/words/api/overview")[1]["languages"]
                              if L["code"] == "it"][0], False, "a computer's rows say nothing of it")
    offers = lambda code, gloss: [{"id": "a" * 32, "name": "laptop", "size": 92000}] if code == "de" else []
    with patch.object(syncpacks, "is_device", lambda: True), patch.object(syncpacks, "offers", offers):
        rows = {L["code"]: L.get("here") for L in me.ask("GET", "/words/api/overview")[1]["languages"]}
    me.look.eq(rows["it"], {"pack": True})
    me.look.eq(rows["de"], {"offered": "laptop", "size": 92000})
    me.look.eq(rows["fr"], None)


@test("the Words door: the hub says a pack that is behind")
@on(Served)
def _(t, me):
    # the phase-2 review's A 4: a pack built by older rules was said on its pair page only, never on the hub
    import wordjobs
    real = wordjobs.pack_state
    behind = lambda code, gloss, *a, **k: dict(real(code, gloss, *a, **k), state="behind", action="build") \
        if code == "it" else real(code, gloss, *a, **k)
    with patch.object(wordjobs, "pack_state", behind):
        rows = {L["code"]: L for L in me.ask("GET", "/words/api/overview")[1]["languages"]}
        if rows["it"]["pairs"]:
            me.look.eq(rows["it"].get("here"), {"pack": True, "behind": "build"})
        import wordspage
        me.look.eq(wordspage._here("it", "en", offers=False), {"pack": True, "behind": "build"})
        me.look.eq(wordspage.gloss_state("it", "en", on_device=False)["say"], "a pack is here, out of date: build it again")
        me.look.eq(wordspage.gloss_state("it", "en", on_device=True)["say"], "a pack is here, out of date")
    t.eq(wordspage._here("it", "en", offers=False), None, "an up-to-date pack is not said on a computer")


@test("the Words door: one size function for the pair page and the reading help")
@on(Served)
def _(t, me):
    # finding 15: the pair's page and Settings -> Reading help draw a size with the same function
    import lookuppage
    page = me.ask("GET", "/words/it-en/")[1]
    me.look.has(lookuppage.SIZE_JS.strip(), page)
    me.look.has(lookuppage.SIZE_JS.strip(), lookuppage.ROW_JS)
    t.eq("1048576" in (lookuppage.ROW_JS + Path(ROOT / "lib" / "words.js").read_text(encoding="utf-8")), False, "nothing counts in 2^20 bytes beside it")


@test("the Words door: the pair page has what its buttons say they cost")
@on(Served)
def _(t, me):
    # findings 6 and 14: "Get the sentences and build" carries the sentences' size; "Get the translation model"
    # always has one -- for a pair not measured yet, the range the measured models span
    import getmt
    st = me.ask("GET", "/words/api/state?code=it&gloss=en")[1]
    me.look.eq(bool(st["corpus"]["installed"]), False)
    me.look.has("download", st["corpus_plan"])
    m = wordspage.machine_state("de", "en")
    if m and not m["have"] and not (m["plan"] or {}).get("download"):
        me.look.eq(m["range"], [min(getmt.MEASURED.values()), max(getmt.MEASURED.values())])


@test("the Words door: the build keeps what did not come apart with its reason")
@on(Served)
def _(t, me):
    # finding 14: each missing thing said once, by the line of what the next build gets first
    me.look.eq(wordspage._why_not("the dictionary could not be fetched (no network answered)", "the dictionary"), "no network answered")
    me.look.eq(wordspage._why_not("the frequency list could not be fetched", "the frequency list"), "it could not be fetched")
    me.look.eq(wordspage._why_not("its server said no", "the dictionary"), "its server said no")


@test("the Words door: a device not let in is refused and one let in studies")
@on(Served)
def _(t, me):
    net = me.network
    lan = [patch.object(net, "where", lambda ip, doc=None: net.LAN),
           patch.object(net, "may_connect", lambda ip, doc=None: True),
           patch.object(net, "needs_code", lambda ip, doc=None: True)]
    for p in lan:
        p.start()
    try:
        with patch.object(net, "let_in", lambda *a, **k: False):
            st, r, _l = me.post("settings", changes={"new_per_day": 21})
            me.look.eq(st, 403)
            me.look.has("has not been let in", r["error"])
        with patch.object(net, "let_in", lambda *a, **k: True):
            me.look.eq(me.post("settings", changes={"new_per_day": None})[0], 200)
            me.look.eq(me.ask("GET", "/words/api/state?code=it&gloss=en")[0], 200)
    finally:
        for p in reversed(lan):
            p.stop()


@test("the Words door: the hub has eight doors and this one counts what is due")
@on(Served)
def _(t, me):
    # eight since a0.8.7 (pages' f2e5dc6c: serve.py HUB_ORDER), the doors' block styled with its rows
    st, html, _l = me.ask("GET", "/")
    browser = html[html.index('class="hub-browser"'):html.index('class="hub-mobile"')]
    mobile = html[html.index('class="hub-mobile"'):]
    doors = re.search(r'<div class="doors"[^>]*>(.*?)\n  </div>\n  <div class="row2">', browser, re.S).group(1)
    me.look.eq(re.findall(r'<a class="door" href="([^"]+)"', doors), ["/books/", "/youtube/", "/texts/", "/words/", "/dictionary/", "/studio/", "/exercises/", "/later/"])
    nav = re.search(r'<nav class="m-doors".*?</nav>', mobile, re.S).group(0)
    me.look.eq(re.findall(r'<a class="m-door" href="([^"]+)"', nav), ["/books/", "/youtube/", "/texts/", "/words/", "/dictionary/", "/studio/", "/exercises/", "/later/"])
    me.look.has('<template data-hub-count="nwdue"></template>', browser)
    me.look.has('<template data-hub-count="nwdue"></template>', mobile)
    r = me.post("next", filter={})[1]
    me.post("answer", unit=r["unit"], reps=r["post"]["reps"], outcome=dict(r["post"], result="wrong"))
    due = me.wordstore.hub_counts("it", "en")["due"]
    me.look.ok(due >= 1)
    st, counts, _l = me.ask("GET", "/__hub/counts")
    m = re.fullmatch(r'<span class="tag" data-count-kind="due" data-counts="([^"]*)">([^<]*)</span>', counts["nwdue"])
    me.look.ok(m is not None, counts["nwdue"])
    per = json.loads(m.group(1).replace("&quot;", '"'))
    me.look.eq((m.group(2), per["it"], per["fa"]), ("%d due" % due, "%d due" % due, "0 due"))


class Solo(Case):
    """Sentences with no translation on the pages (the a0.8.0 improvements' 5.3 and 7.4): the pair's page names
    the source and how many words it helps, says when its sentences are of an older format, and a word's page
    shows such a sentence with no translation and where it came from."""

    def setUp(self):
        import corpus
        import wordpack
        import wordstore
        tmp = Path(self.tmp)
        self.put(patch.object(corpus, "CORPUS_DIR", str(tmp / "corpus")),
                 patch.object(wordpack, "CORPUS_DIR", str(tmp / "corpus")),
                 patch.object(wordstore, "WORDS_DIR", str(tmp / "words")))
        wordstore._PACKS.clear()
        self.corpus = corpus


@test("the Words door: the pair page names the source and the words it helps")
@on(Solo)
def _(t, me):
    H = wordspage.helps
    me.look.has("sentences with no translation, shown with the dictionary's meaning (41 words had too few "
                  "translated ones)", H({"used": {"solo": 90}, "solo_words": 41}, "fa"))
    t.eq(H({"used": {"solo": 0}, "solo_words": 0}, "fa"), [], "none used, none said")


@test("the Words door: sentences of an older format are said so")
@on(Solo)
def _(t, me):
    import sqlite3
    me.look.eq(wordspage.corpus_state("fa", "en"), {"installed": False})
    c = me.corpus.create(me.corpus.path_for("fa", "en"))
    c.execute("INSERT INTO meta VALUES ('solo', '120')")
    c.commit()
    c.close()
    st = wordspage.corpus_state("fa", "en")
    me.look.eq((st["format"], st["old"], st["solo"]), (3, False, "120"))
    # format 2: the same tables less the sentences with no translation
    path = me.corpus.path_for("fa", "en")
    c = sqlite3.connect(path)
    c.executescript("DROP TABLE solo; DROP TABLE stok; DROP TABLE coll;")
    c.commit()
    c.close()
    os.utime(path, (time.time() + 5, time.time() + 5))
    st = wordspage.corpus_state("fa", "en")
    me.look.eq((st["format"], st["old"]), (2, True))


@test("the Words door: a word's page shows a sentence with no translation")
@on(Solo)
def _(t, me):
    import wordpack
    words_fixture.italian(wordpack.path_for("it", "en"), extra=words_fixture.solo_words()).close()
    page = wordspage.word_page("it", "en", "forno")
    me.look.eq(page.count("data-no-translation"), 2)
    me.look.has("A sentence a person wrote on Tatoeba, with no translation: the meaning shown is the "
                  "dictionary&#x27;s.", page)
    me.look.has('href="https://tatoeba.org/sentences/show/7001"', page)
    me.look.has("by lucia", page)
    me.look.has("CC BY 2.0 FR", page)
    me.look.eq(page.count("data-keep-ref="), 2)


class ExerciseView(Case):
    """What the study page reads of an exercise (a0.8.3, the page's side of fixes.md 4, 14 and 18): exercise_view
    passes `after`, `self_rate` and `footnotes_before`; the exercise is drawn with the line made for before the
    answer, and the full line is drawn for after it, a picture held back from "Choose the meaning" credited there."""

    MD = (":::exercise single-choice\nprompt: Choose the meaning. [Yo veo tilo hoy.]{tl}[^o]\n"
          "- [x] lime tree\n- [ ] oven\n:::\n")

    def view(self, **ex):
        base = {"form": 5, "graded": "auto", "markdown": self.MD, "word": {"key": "tilo"}, "origin": {}}
        base.update(ex)
        return wordspage.exercise_view("es", {"state": "ok", "kind": "review", "unit": "tilo", "counts": {},
                                              "post": {}, "exercise": base})


@test("the Words door: the line before and after the answer")
@on(ExerciseView)
def _(t, me):
    r = me.view(footnotes="[^o]: An example sentence. Wiktionary, tilo; CC BY-SA 4.0.\n"
                            "[^p]: Pictogram 2317. Pictograms author: Sergio Palao.",
                  footnotes_before="[^o]: An example sentence. Wiktionary; CC BY-SA 4.0.",
                  after={"picture": 2317}, self_rate=None)
    notes = re.search(r'<section class="footnotes">.*?</section>', r["html"], re.S).group(0)
    me.look.has("Wiktionary; CC BY-SA 4.0", notes)
    t.eq("tilo" in notes, False, "the entry's name waits for the answer")
    me.look.eq(r["after"]["picture"], 2317)
    me.look.has("Wiktionary, tilo", r["after"]["notes_html"])
    t.eq("Pictogram 2317" in r["after"]["notes_html"], True, "the picture held back is credited after the answer")
    me.look.ok(r["after"]["notes_html"].startswith('<section class="footnotes">'))
    me.look.eq(r["footnotes_before"], "[^o]: An example sentence. Wiktionary; CC BY-SA 4.0.")


@test("the Words door: self rate passed and an older exercise unchanged")
@on(ExerciseView)
def _(t, me):
    me.look.eq(me.view(form=2, self_rate="gap", footnotes="[^o]: x.")["self_rate"], "gap")
    r = me.view(footnotes="[^o]: Tatoeba #1.")
    me.look.eq(r["after"], {"picture": None})
    me.look.has("Tatoeba #1", r["html"])


class Lists(Case):
    pass


@test("the Words door: the app mode lets the door's pages in")
@on(Lists)
def _(t, me):
    import appframe
    for p in ("/words/", "/words/it-en/", "/words/it-en/study", "/words/it-en/word/cane"):
        me.look.ok(appframe.allowed(p), p)
    bar = (ROOT / "lib" / "appbar.js").read_text(encoding="utf-8")
    for kind in ("'words'", "'wordpair'", "'wordpage'", "'wordstudy'"):
        me.look.has("[" + kind, bar)


@test("the Words door: the door glyph is a word of the nastaliq font")
@on(Lists)
def _(t, me):
    import nastaliqwords
    me.look.has("واژه‌ها", nastaliqwords.word_set())
    me.look.has("واژه‌ها", nastaliqwords.font_words())
