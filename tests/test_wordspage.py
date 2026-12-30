# SPDX-License-Identifier: GPL-3.0-or-later
"""The Words door's pages and routes (a0.8.0, lib/wordspage.py), on serve.py's own Handler.

    python3 -m unittest tests/test_wordspage.py

The routes and what each answers; the gate (a device not let in is refused a write, one let in studies, as on
the decks); the hub's sixth door and its due count; Keep this one landing in an ordinary deck; the pack's build
as a task; the app mode's lists.  The pages: tests/smart/page/words.mjs and words-study.mjs.  Every store is in a temporary tree:
the practice packs, words/, the decks, the tasks, prefs, network, offline's memories.
"""
import http.client
import json
import os
import re
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
import words_fixture                                           # noqa: E402
import wordspage                                               # noqa: E402
import writtensource                                           # noqa: E402


def stamp_written(c, code, gloss):
    """The pair's written file recorded in a stand-in builder's pack (meta has.written), as the real builder records it
    (wordpack, a0.8.7): a pack without it is behind the file that ships with Parseh (wordjobs._written_behind)."""
    st = writtensource.stamp(code, gloss)
    if st:
        has = json.loads(c.execute("SELECT value FROM meta WHERE key = 'has'").fetchone()[0])
        c.execute("UPDATE meta SET value = ? WHERE key = 'has'", (json.dumps(dict(has, written=st)),))
        c.commit()


class Served(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import serve
        import network
        import offline
        import prefs
        import drafts
        import tasks
        import wordpack
        import wordstore
        import corpus
        import decks
        import getarasaac
        import lookup
        import writtensource
        import analysisconfig
        import latexthemes
        import prompts
        import speechconfig
        import languages
        import syncpeer
        cls.serve, cls.network, cls.wordstore, cls.wordpack, cls.decks = serve, network, wordstore, wordpack, decks
        cls._td = tempfile.TemporaryDirectory()
        tmp = Path(cls._td.name)
        cls.tmp = tmp
        cls.patches = [
            patch.object(serve.Handler, "log_request", lambda *a, **k: None),
            patch.object(network, "STORE", str(tmp / "config" / "network.json")),
            patch.object(prefs, "STORE", str(tmp / "config" / "prefs.json")),
            patch.object(drafts, "STORE", str(tmp / "config" / "drafts.json")),
            patch.object(tasks, "STORE", str(tmp / "config" / "tasks")),
            patch.object(offline, "DIGESTS", str(tmp / "config" / "digests.json")),
            patch.object(offline, "WHERES", str(tmp / "config" / "wheres.json")),
            patch.object(wordpack, "CORPUS_DIR", str(tmp / "corpus")),
            patch.object(corpus, "CORPUS_DIR", str(tmp / "corpus")),
            patch.object(wordstore, "WORDS_DIR", str(tmp / "words")),
            patch.object(lookup, "DICT_DIR", str(tmp / "dict")),
            # the written database: none here (this class's packs are made by hand, with no stamp of the file)
            patch.object(writtensource, "SHIPPED", str(tmp / "written")),
            patch.object(getarasaac, "ARASAAC_DIR", str(tmp / "arasaac")),
            # every other store a request may write, at the temporary tree too (never the checkout's config/)
            patch.object(analysisconfig, "STORE", str(tmp / "config" / "analysis.json")),
            patch.object(latexthemes, "STORE", str(tmp / "config" / "latex.json")),
            patch.object(prompts, "STORE", str(tmp / "config" / "prompts.json")),
            patch.object(speechconfig, "CONFIG", str(tmp / "config" / "speech.json")),
            patch.object(languages, "PERSONAL", str(tmp / "config" / "languages.json")),
            patch.object(syncpeer, "STORE", str(tmp / "config" / "peers.json")),
            # the studio's start-up is not this module's to test: its fonts and its library are not needed here
            patch.object(serve, "studio_started", lambda: None),
            # no network: a build here fetches what it lacks first (a dictionary, a frequency list); a unit test
            # never downloads
            patch("urllib.request.urlopen", side_effect=OSError("no network in this test")),
        ]
        for p in cls.patches:
            p.start()
        cls.decks_was = decks.DIR
        decks.set_dir(tmp / "exercises")
        network._CACHE.update({"key": None, "doc": None})
        words_fixture.italian(wordpack.path_for("it", "en")).close()
        cls.srv = serve.Server(("127.0.0.1", 0), serve.Handler, None)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        cls.decks.set_dir(cls.decks_was)
        for p in reversed(cls.patches):
            p.stop()
        cls.network._CACHE.update({"key": None, "doc": None})
        cls._td.cleanup()

    def ask(self, method, path, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        data = None if body is None else json.dumps(body).encode("utf-8")
        c.request(method, path, body=data, headers={"Content-Type": "application/json"} if data else {})
        r = c.getresponse()
        text = r.read().decode("utf-8", "replace")
        loc = r.getheader("Location") or ""
        c.close()
        try:
            return r.status, json.loads(text), loc
        except ValueError:
            return r.status, text, loc

    def post(self, what, **body):
        body.setdefault("code", "it")
        body.setdefault("gloss", "en")
        return self.ask("POST", "/words/api/" + what, body)

    # ------------------------------------------------------------------ the pages
    def test_the_pages_answer_and_a_pair_that_is_not_one_is_not_found(self):
        st, _b, loc = self.ask("GET", "/words")
        self.assertEqual((st, loc), (302, "/words/"))
        st, page, _l = self.ask("GET", "/words/")
        self.assertEqual(st, 200)
        self.assertIn('data-words-page="door"', page)
        self.assertIn("/lib/words.js", page)
        st, page, _l = self.ask("GET", "/words/it-en/")
        self.assertEqual(st, 200)
        self.assertIn('data-words-page="pair" data-code="it" data-gloss="en"', page)
        self.assertEqual(self.ask("GET", "/words/it-en")[2], "/words/it-en/")
        st, page, _l = self.ask("GET", "/words/it-en/study")
        self.assertEqual(st, 200)
        # the studio's look and its renderer, as a deck's study page
        for s in ("/studio/static/app.css", "/studio/static/app.js", "/lib/words.js", 'data-words-page="study"',
                  'id="btn-origin"'):
            self.assertIn(s, page)
        for bad in ("/words/xx-en/", "/words/it-it/", "/words/it-en/nothing", "/words/it-en/word/%ZZ"):
            self.assertEqual(self.ask("GET", bad)[0], 404, bad)

    def test_a_words_page_says_its_senses_and_its_sentences_and_where_each_came_from(self):
        st, page, _l = self.ask("GET", "/words/it-en/word/cane")
        self.assertEqual(st, 200)
        self.assertIn("<b>dog</b>", page)
        self.assertEqual(page.count('class="wd-sent"'), 4)
        self.assertIn('href="https://tatoeba.org/sentences/show/1001"', page)
        self.assertIn("through French: &ldquo;Mon frère a un petit chien.&rdquo;", page)
        # a0.8.0 review, point 7: the middle sentence's author, and its language by name
        self.assertIn('#2</a> by carla (French)', page)
        self.assertEqual(page.count("data-keep-ref="), 4)
        # the a0.8.0 UI review (finding 8): each sentence's button says what it does, and the word's line says
        # what is on now while its button names the change, in the learner's words (never "the bank")
        self.assertEqual(page.count(">Copy into a deck…</button>"), 4)
        self.assertNotIn("Keep this", page)
        self.assertIn("You type this word once you know it a little.", page)
        self.assertIn(">Let me choose this word, not type it</button>", page)
        self.assertNotIn("bank", re.sub(r"<[^>]+>", "", page).replace("Bank", ""))
        self.assertIn(">Ask me to type this word again</button>", wordspage.form1_line("cane", True))
        self.assertIn("You choose this word from four, and never type it.", wordspage.form1_line("cane", True))
        self.assertEqual(self.ask("GET", "/words/it-en/word/nonesuch")[0], 404)
        # one of the learner's own chunks says whether it came from a book or a video, and where in it
        st, page, _l = self.ask("GET", "/words/it-en/word/topo")
        self.assertIn("your own video", page)
        self.assertIn("from the video Un video, line 2, chunk 1", page)
        # a0.8.5's look-and-use review: a book's chunk number is not said -- a learner does not know it (the data
        # keeps it); the book's title is
        said = wordspage.origin_html({"kind": "book", "book": "Il libro", "place": "chunk 7495", "source": "own"})
        self.assertIn("from the book Il libro", said)
        self.assertNotIn("7495", said)
        # THE LIST'S ORDER (a0.8.5, the books-first brief D): his own chunk first, before the collection's sentence
        # (the pack's order puts it second)
        self.assertEqual(re.findall(r'class="wd-sent[^"]*" data-ref="([^"]*)"', page), ["chunk:abc123:1.0", "tatoeba:1006-5006"])

    # ------------------------------------------------------------------ the API
    def test_state_says_the_pack_the_levels_and_the_settings(self):
        st, s, _l = self.ask("GET", "/words/api/state?code=it&gloss=en")
        self.assertEqual(st, 200)
        self.assertEqual(s["pack"]["state"], "current")
        self.assertEqual([x["level"] for x in s["levels"]], [1, 2])
        self.assertEqual(s["settings"]["new_per_day"], 20)
        self.assertEqual(s["not_english"], "")
        st, s, _l = self.ask("GET", "/words/api/state?code=it&gloss=fr")
        self.assertEqual(s["pack"]["state"], "missing")
        self.assertIn("Glossed in French", s["not_english"])
        # a0.8.0 review, point 8: topics are not lost to another gloss (WordNet's come through the
        # dictionary's English meanings)
        self.assertNotIn("WordNet", s["not_english"])
        self.assertIn("topics", s["not_english"].partition("work the same")[0])
        self.assertEqual(self.ask("GET", "/words/api/state?code=it&gloss=it")[0], 404)

    def test_a_pack_glossed_through_translation_tables_says_so(self):
        # lane T (C10): an English pack glossed in Italian takes its meanings from the translation tables, and
        # the pair's page no longer says it has no dictionary-led senses
        with mock.patch.object(wordspage, "pack_state", lambda c, g: {"state": "current", "table_senses": True}):
            s = wordspage.state("en", "it")
        self.assertIn("translation tables", s["not_english"])
        self.assertNotIn("no dictionary-led senses", s["not_english"])
        with mock.patch.object(wordspage, "pack_state", lambda c, g: {"state": "current"}):
            self.assertIn("no dictionary-led senses", wordspage.state("en", "it")["not_english"])

    def test_the_pack_says_which_sources_and_helps_it_used(self):
        # a0.8.0 review, point 8: "senses split by translation" was said whatever split them, WordNet
        # and ARASAAC were never named, and an installed source was taken for a used one
        st, s, _l = self.ask("GET", "/words/api/state?code=it&gloss=en")
        has = s["pack"]["has"]
        self.assertIn("senses split by translation with the dictionary's help", has)
        self.assertIn("topics from WordNet", has)
        self.assertIn("sentences through a third language", has)
        self.assertIn("your own glossed chunks", has)
        self.assertNotIn("Wiktionary's example sentences", has)       # the table is there, none was used
        self.assertIn("ARASAAC's pictograms (through the words' English meanings)", has)
        H = wordspage.helps
        self.assertIn("senses split by translation from the sentences alone (the dictionary names its meanings "
                      "in another language)", H({"senses_by": "corpus", "dictionary": True}, "it"))
        self.assertIn("senses split by translation from the sentences alone (no dictionary of the language is "
                      "installed)", H({"senses_by": "corpus", "dictionary": False}, "it"))
        self.assertEqual(H({"topics_by": {"wiktionary": 3, "wordnet": 9, "arasaac": 2, "shelf": 1}}, "it"),
                         ["topics from Wiktionary's labels, WordNet and ARASAAC", "your books and videos as topics"])
        self.assertEqual(H({"pivots": True, "used": {"pivots": 0}}, "fa"), [])   # an empty pivot table
        # C8: the basic-concept check, in words for the page
        self.assertIsNone(wordspage.core_summary(""))
        cs = wordspage.core_summary(json.dumps({"list": "the Swadesh list", "concepts": 207, "covered": 150, "seeded": 1,
                                                "levels": 2, "missing": [{"concept": "fish", "word": "pesce",
                                                                          "status": "seeded"}]}))
        self.assertEqual((cs["covered"], cs["missing"][0]["said"]), (150, "taught as a word card"))
        # 7.2: how many words were moved up to level 2 for their concept; none said by a pack built before
        self.assertIsNone(cs["moved"])
        self.assertEqual(wordspage.core_summary(json.dumps({"concepts": 207, "moved": 48}))["moved"], 48)
        # C10: the translation tables, as senses (en-it) or as confirmation (it-en)
        self.assertIn("senses split by translation with Wiktionary's translation tables (812 words glossed by them)",
                      H({"senses_by": "tables+corpus", "table_glosses": 812}, "en"))
        self.assertIn("40 translations confirmed by the English dictionary's translation tables",
                      H({"translation_tables": "confirm", "table_confirmed": 40}, "it"))
        # C9: the own list, and the English one word by word
        self.assertEqual(H({"pictograms": "fa", "pictograms_through_en": 469}, "fa"),
                         ["ARASAAC's pictograms (the language's own list, and the English one for 469 more words "
                          "through their English meanings)"])
        self.assertEqual(H({"pictograms": "en"}, "en"), ["ARASAAC's pictograms"])
        # the sentence lengths the pack chose (A4), in the corpus's own units, and the glossed harder words (A5)
        self.assertEqual(H({"helped": 12}, "ja", {"short": 5, "min": 8, "max": 20, "by": "corpus"}),
                         ["sentences of 8 to 20 pieces (5 to 7 when a word has few), the lengths this pair's "
                          "sentences have", "a harder word in 12 sentences, its meaning shown on a tap"])
        self.assertEqual(H({}, "ca", {"short": 4, "min": 6, "max": 15, "by": "default"}),
                         ["sentences of 6 to 15 words (4 to 5 when a word has few), Italian's: too few sentences "
                          "to measure their own"])
        self.assertEqual(H({}, "tr", {"short": 4, "min": 5, "max": 15, "by": "corpus"}),
                         ["sentences of 5 to 15 words (4 when a word has few), the lengths this pair's sentences have"])
        # a pack built before these counts says what it said
        self.assertEqual(H({"examples": True, "topics": True, "pivots": True}, "it"),
                         ["Wiktionary's example sentences", "topics", "sentences through a third language"])

    def test_next_draws_the_exercise_and_an_answer_is_written(self):
        st, r, _l = self.post("next", filter={})
        self.assertEqual((st, r["state"]), (200, "ok"))
        self.assertIn('<section class="exercise"', r["html"])
        for k in ("accept", "near", "judge_lang", "origin", "post", "preview", "markdown", "footnotes", "word_url"):
            self.assertIn(k, r)
        # what the exercise asks, for the study page to say over it (the a0.8.0 UI review, finding 10)
        self.assertIn(r["label"], ("Choose the missing word", "Type the missing word", "Choose the meaning",
                                   "Type the word", "Type the meaning", "Recall the word", "Recall the meaning",
                                   "Type the word for the picture", "Name the picture", "Choose the picture",
                                   "Choose the word for the picture", "Build the sentence", "Translate the sentence"))
        st, a, _l = self.post("answer", unit=r["unit"], reps=r["post"]["reps"],
                              outcome=dict(r["post"], result="wrong", typed="x"))
        self.assertEqual((st, a["rating"]), (200, "again"))
        # the same answer again is to a word that has moved on
        st, a, _l = self.post("answer", unit=r["unit"], reps=r["post"]["reps"], outcome=dict(r["post"], result="right"))
        self.assertEqual((st, a.get("conflict")), (409, "reviewed"))
        st, w, _l = self.ask("GET", "/words/api/word?code=it&gloss=en&key=" + r["unit"].split("|")[0])
        self.assertTrue(any(u["answers"] for u in w["units"]))

    def test_the_verdict_is_the_servers_judge(self):
        for typed, want in (("cane", "right"), ("Cane", "right"), ("cana", "typo"), ("cani", "near"), ("gatto", "wrong")):
            st, v, _l = self.ask("POST", "/words/api/judge", {"lang": "it", "accept": ["cane"], "near": ["cani"],
                                                              "typed": typed})
            self.assertEqual((st, v["verdict"]), (200, want), typed)
        self.assertEqual(self.ask("POST", "/words/api/judge", {"lang": "it", "accept": "cane", "typed": "x"})[0], 400)

    def test_the_judge_says_right_mind_the_spelling(self):
        """fixes.md 13 `fold` (a0.8.3): the route returns judge_detail's `spelling` -- right but for an accent -- for the
        page's "Right — mind the spelling"; a plain right answer says false."""
        st, v, _l = self.ask("POST", "/words/api/judge", {"lang": "it", "accept": ["città"], "near": [], "typed": "citta"})
        self.assertEqual((st, v["verdict"], v.get("spelling")), (200, "right", True))
        st, v, _l = self.ask("POST", "/words/api/judge", {"lang": "it", "accept": ["città"], "near": [], "typed": "città"})
        self.assertEqual((st, v["verdict"], v.get("spelling")), (200, "right", False))

    def test_the_judge_takes_every_answer_an_exercise_holds(self):
        """a0.8.3, after the second measurement of the Words fixes: a typed word card holds every form and synonym of
        its word in `accept` (fixes.md 12 (A)), often more than the 50 the door took, so the card could not be marked.
        126 accepted and 300 near are marked now; the door's bound is wordgen's (JUDGE_MAX_*), the same make() keeps
        to, and a request past it is still refused -- by count, by bytes, and a typed answer too long."""
        import wordgen
        accept = ["cane"] + ["cane%d" % i for i in range(125)]
        near = ["cani%d" % i for i in range(300)]
        for typed, want in (("cane124", "right"), ("cani299", "near"), ("gatto", "wrong")):
            st, v, _l = self.ask("POST", "/words/api/judge", {"lang": "it", "accept": accept, "near": near,
                                                              "typed": typed})
            self.assertEqual((st, v.get("verdict")), (200, want), typed)            # a0.8.3 as merged: 400
        n = wordgen.JUDGE_MAX_ANSWERS
        st, v, _l = self.ask("POST", "/words/api/judge", {"lang": "it", "accept": ["cane"] + ["c%d" % i for i in range(n - 1)],
                                                          "near": [], "typed": "c%d" % (n - 2)})
        self.assertEqual((st, v.get("verdict")), (200, "right"))                    # at the bound: taken
        for accept, near, typed in (
                (["cane"] + ["c%d" % i for i in range(n)], [], "cane"),             # one answer more
                (["cane"], ["c%d" % i for i in range(n)], "cane"),                  # counted with `near`
                (["cane", "x" * wordgen.JUDGE_MAX_BYTES], [], "cane"),              # past the bytes
                (["cane"], [], "c" * (wordgen.JUDGE_MAX_TYPED + 1))):               # typed too long
            st, v, _l = self.ask("POST", "/words/api/judge", {"lang": "it", "accept": accept, "near": near, "typed": typed})
            self.assertEqual(st, 400, (len(accept), len(near), len(typed)))

    def test_recall_looks_for_every_form_an_exercise_holds(self):
        """The same bound for recall's door: a Turkish verb has up to 941 forms in a measured pack, and the door read the
        first 200 of the list (the longest first), so a short form typed was "not in what you wrote"."""
        import wordgen
        forms = ["parola%03d" % i for i in range(600)] + ["cane"]
        st, v, _l = self.post("found", forms=forms, typed="il cane dorme")
        self.assertEqual((st, v.get("found")), (200, "cane"))                       # a0.8.3 as merged: None
        self.assertLessEqual(len(forms), wordgen.JUDGE_MAX_ANSWERS)

    def test_a_word_added_by_hand_and_added_again(self):
        st, r, _l = self.post("add", text="uva")
        self.assertEqual(st, 200)
        self.assertEqual(r["found"][0]["head"], "uva")
        st, r, _l = self.post("add-confirm", word="uva", meaning="grapes", sentence="")
        self.assertEqual(r["state"], "added")
        st, r, _l = self.post("add-confirm", word="uva", meaning="grapes")
        self.assertEqual(r["state"], "already")
        st, r, _l = self.post("add", text="uva")
        self.assertTrue(r["found"][0]["studying"])

    def test_bad_sentence_is_blocked_and_settings_are_checked(self):
        st, r, _l = self.post("block", ref="tatoeba:1001-5001", src="Il cane dorme")
        self.assertEqual((st, r["state"]), (200, "ok"))
        self.assertIn("tatoeba:1001-5001", self.wordstore.blocked("it", "en"))
        st, r, _l = self.post("settings", changes={"cards": "flip"})
        self.assertEqual((st, r["settings"]["cards"]), (200, "flip"))
        st, r, _l = self.post("settings", changes={"cards": "sideways"})
        self.assertEqual(st, 400)
        self.assertIn("cards must be one of", r["error"])
        self.post("settings", changes={"cards": None})

    def test_keep_this_one_lands_in_an_ordinary_deck_with_its_origin(self):
        st, r, _l = self.post("keep", unit="gatto", ref="tatoeba:1005-5005")
        self.assertEqual((st, r["state"]), (200, "kept"), r)
        self.assertEqual(r["deck"]["name"], "Words · Italian")
        deck = [d for d in self.decks.list_decks(lang="it") if d["name"] == "Words · Italian"]
        self.assertEqual(len(deck), 1)
        items = self.decks.list_items(deck[0]["folder"], deck[0]["slug"])
        items = items.get("items", items) if isinstance(items, dict) else items
        self.assertIn("Tatoeba #1005 by ann", json.dumps(items, ensure_ascii=False))
        # kept again: found in the same deck, not a second one
        st, r, _l = self.post("keep", unit="gatto", ref="tatoeba:1005-5005")
        self.assertEqual(r["state"], "already")
        st, d, _l = self.ask("GET", "/words/api/decks?code=it&gloss=en")
        self.assertEqual([x["name"] for x in d["decks"]], ["Words · Italian"])
        self.assertEqual(self.post("keep", unit="gatto", ref="tatoeba:9-9")[0], 404)

    def test_keep_copies_the_pictures_that_exist_and_credits_only_those(self):
        # lane E: a kept exercise's footnote credited a pictogram whose picture was not on the disk
        md = (":::exercise fill-blanks\nprompt: Complete the sentence. The dog sleeps.[^o][^p]\n"
              "image: images/arasaac-2317.png\ntext: [Il [[w]] dorme.]{tl}\n- [w] [cane]{tl}\n"
              "- [ ] [gatto]{tl}\n:::")
        notes = ("[^o]: A sentence and its translation. Tatoeba #1 by ann; CC BY 2.0 FR.\n"
                 "[^p]: Pictogram 2317. Pictograms author: Sergio Palao. Origin: ARASAAC.")
        st, r, _l = self.post("keep", markdown=md, footnotes=notes)
        self.assertEqual((st, r["state"]), (200, "kept"), r)
        got = json.dumps(self.decks.list_items(r["deck"]["folder"], r["deck"]["slug"]), ensure_ascii=False)
        self.assertNotIn("arasaac-2317", got)
        self.assertNotIn("Pictogram", got)
        self.assertNotIn("[^p]", got)
        self.assertIn("Tatoeba #1 by ann", got)
        # where the picture is here, it is copied and credited
        pics = self.tmp / "arasaac" / "pictograms"
        pics.mkdir(parents=True, exist_ok=True)
        (pics / "2317.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        st, r, _l = self.post("keep", markdown=md.replace("dorme", "dorme sempre"), footnotes=notes)
        self.assertEqual(r["state"], "kept", r)
        got = json.dumps(self.decks.list_items(r["deck"]["folder"], r["deck"]["slug"]), ensure_ascii=False)
        self.assertIn("images/arasaac-2317.png", got)
        self.assertIn("Pictogram 2317. Pictograms author", got)
        # an exercise that IS its pictures cannot be kept without them
        choice = (":::exercise single-choice\nprompt: Which picture is [cane]{tl}?[^o][^p]\n"
                  "- [x] ![picture 1](images/arasaac-2317.png)\n- [ ] ![picture 2](images/arasaac-2400.png)\n:::")
        st, r, _l = self.post("keep", markdown=choice, footnotes=notes)
        self.assertEqual(st, 409)
        self.assertIn("not on this computer", r["error"])

    def test_a_computer_without_sentences_asks_no_other_computer_to_build_a_pack(self):
        # a0.8.0, workstream 6: the job "words-pack" and its sheet ("Build it on another computer") are gone.  Since
        # a0.8.2 a computer takes a pack another computer already built, as a device does (tests/test_sync_packs.py):
        # its state lists the offers -- none here, no partner -- and a tap for a computer that offered none is refused
        st, s, _l = self.ask("GET", "/words/api/state?code=de&gloss=en")
        self.assertEqual((s["pack"]["state"], s["corpus"]["installed"], s["device"]), ("missing", False, False))
        self.assertNotIn("job", s)
        self.assertEqual(s["offers"], [])
        self.assertEqual(self.ask("GET", "/words/api/from?code=de&gloss=en")[0], 404)
        self.assertEqual(self.post("pack-ask", code="de")[0], 404)
        st, r, _l = self.post("pack-get", code="de", **{"from": "0" * 32})
        self.assertEqual(st, 409, r)
        self.assertIn("has not offered this pack", r["error"])

    def test_the_build_runs_as_a_task_and_says_how_far_it_has_got(self):
        import corpus
        c = corpus.create(corpus.path_for("ja", "en"))
        c.close()
        steps = threading.Event()
        # the build never outlives its test: one held past the class's end finished with the patches gone and
        # wrote its job into the checkout's config/tasks
        self.addCleanup(steps.set)

        def build(code, gloss, say=print, progress=None, cancel=None):
            say("Reading the sentences")
            # as the real builder reports it (download.Meter): done, total and the phase -- a page that took two
            # arguments failed every real build at its first tick (a0.8.0 lane G)
            progress(1, 2, None)
            steps.wait(10)
            path = self.wordpack.path_for(code, gloss)
            c = words_fixture.japanese(path)
            stamp_written(c, code, gloss)
            c.close()
            return path
        with patch.object(self.wordpack, "build", build, create=True):
            st, r, _l = self.post("build", code="ja")
            self.assertEqual(st, 200)
            # asked again while it runs: the same task
            self.assertEqual(self.post("build", code="ja")[1]["task"], r["task"])
            # the job starts before the builder speaks (it first looks for what it lacks): wait for its line
            for _ in range(100):
                st, b, _l = self.ask("GET", "/words/api/build?code=ja&gloss=en")
                if b["build"]["line"] == "Reading the sentences" and b["build"]["total"] == 2:
                    break
                time.sleep(0.05)
            self.assertEqual((b["build"]["state"], b["build"]["line"], b["build"]["total"]), ("running", "Reading the sentences", 2))
            steps.set()
            for _ in range(100):
                b = self.ask("GET", "/words/api/build?code=ja&gloss=en")[1]
                if b["build"]["state"] != "running":
                    break
                time.sleep(0.05)
            self.assertEqual((b["build"]["state"], b["pack"]["state"]), ("done", "current"))
            # the pair is thin and has no dictionary: the build asked for it first and went on without it
            # a pair with no sentences is told to get them first
            st, r, _l = self.post("build", code="de")
            self.assertEqual(st, 409)
            self.assertIn("Get the sentences first", r["error"])
        # and a Parseh without the builder (another lane's) says so, not a traceback
        with patch.object(self.wordpack, "build", None, create=True):
            st, r, _l = self.post("build", code="ja")
            self.assertEqual(st, 501)
            self.assertIn("cannot build a practice pack", r["error"])

    def test_a_corpus_fetched_again_rebuilds_its_pack_as_a_task_of_its_own(self):
        # lane K: the spec's "A rebuild of the corpus rebuilds the pack" -- through the reading help's own job
        # (serve._reading_work, which a Get, a Rebuild, a queue's step and a resume all run)
        import corpus
        import types
        ser = self.serve
        words_fixture.persian(self.wordpack.path_for("fa", "en")).close()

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
            path = self.wordpack.path_for(code, gloss)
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
                b = self.ask("GET", "/words/api/build?code=fa&gloss=en")[1]
                if b["build"] and b["build"]["state"] not in ("running", "waiting"):
                    return b
                time.sleep(0.05)
            self.fail("the pack's build never ended")
        with patch.object(ser, "_reading_module", lambda kind: fake), \
                patch.object(self.wordpack, "build", build, create=True):
            st = corpus_job("fa-en")
            self.assertEqual((st["say"], st["error"], st["running"]), ("done", "", False), st)
            self.assertTrue(st.get("pack_task"), "the pack's build follows the corpus's job: %r" % st)
            # a task like any build: on the pair's page, with its line and its progress, and on the activity list
            for _ in range(100):
                b = self.ask("GET", "/words/api/build?code=fa&gloss=en")[1]
                if b["build"] and b["build"]["total"]:
                    break
                time.sleep(0.05)
            self.assertEqual((b["build"]["id"], b["build"]["state"], b["build"]["total"]),
                             (st["pack_task"], "running", 2))
            self.assertIn(st["pack_task"], [t["id"] for t in __import__("tasks").live()])
            go.set()
            b = wait_done()
            self.assertEqual((b["build"]["state"], b["pack"]["state"]), ("done", "current"))
            self.assertEqual(built, [("fa", "en")])
            # a pair with sentences and no pack: nothing is built behind the learner's back
            st = corpus_job("es-en")
            self.assertEqual((st["error"], st.get("pack_task")), ("", None))
            # the build fails: the corpus's job still ended well, and the old pack is what is there
            kept = Path(self.wordpack.path_for("fa", "en")).read_bytes()
            st = corpus_job("fa-en")
            self.assertEqual(st["error"], "")
            b = wait_done()
            self.assertEqual(b["build"]["state"], "failed")
            self.assertEqual(Path(self.wordpack.path_for("fa", "en")).read_bytes(), kept)
            # and whatever the pack's side throws, the corpus's job is not failed by it
            with patch.object(__import__("wordspage"), "rebuild_after_corpus",
                              lambda c, g: (_ for _ in ()).throw(RuntimeError("no"))):
                st = corpus_job("fa-en")
            self.assertEqual((st["say"], st["error"], st.get("pack_task")), ("done", "", None))

    def test_a_device_still_gets_sentences_for_the_reading_help_and_builds_nothing(self):
        # S1 6.1: "A device still gets sentences for the reading help as before; it makes no pack from them."  The
        # reading help's own route (what the device's Settings -> Reading help posts), in the app mode: the
        # sentences are fetched and kept, the corpus's job ends well, and no build follows -- though the pair has
        # a pack (one a computer sent) that a computer would build again after new sentences.
        import corpus
        import syncpacks
        import types
        ser = self.serve
        built = []

        def fetch(code, gloss="en", keep=False, say=print, progress=None, cancel=None):
            c = corpus.create(corpus.path_for(code, gloss))
            c.execute("INSERT OR REPLACE INTO meta VALUES ('built', '2026-12-10')")
            c.commit()
            c.close()
        path = corpus.path_for("it", "en")
        self.addCleanup(lambda: os.path.exists(path) and os.unlink(path))
        pack = Path(self.wordpack.path_for("it", "en")).read_bytes()
        with patch.object(syncpacks, "is_device", lambda: True), \
                patch.object(ser, "_reading_module", lambda kind: types.SimpleNamespace(build=fetch)), \
                patch.object(self.wordpack, "build", lambda *a, **k: built.append(a), create=True):
            self.assertTrue(self.ask("GET", "/words/api/state?code=it&gloss=en")[1]["device"])
            st, r, _l = self.ask("POST", "/lookup/api/getcorpus", {"code": "it", "gloss": "en"})
            self.assertEqual((st, r.get("ok")), (200, True), r)
            for _ in range(200):
                job = ser.reading_job("corpus", "it-en") or {}
                if not job.get("running"):
                    break
                time.sleep(0.05)
            self.assertEqual((job.get("running"), job.get("error"), job.get("say")), (False, "", "done"), job)
            self.assertTrue(corpus.available("it", "en"), "the sentences are here, for the reading help")
            self.assertIsNone(job.get("pack_task"), "and no build follows them on a device")
            b = self.ask("GET", "/words/api/build?code=it&gloss=en")[1]
            self.assertIsNone(b["build"], b)
        self.assertEqual(built, [], "nothing was built")
        self.assertEqual(Path(self.wordpack.path_for("it", "en")).read_bytes(), pack, "the pack here is as it came")

    # ------------------------------------------------------------------ the a0.8.0 UI review (lane U2)
    def test_a_device_says_its_paired_computers_and_which_answer_just_now(self):
        # decision 3: a device with no pack shows "Pair a computer" with none paired, and "<computer> does not
        # answer just now" when it is away -- asked after the page is drawn, each computer given a few seconds
        import syncpacks
        import syncpeer
        on, off = "a" * 32, "b" * 32
        parts = [{"id": on, "name": "laptop"}, {"id": off, "name": "office"}, {"id": "c" * 32, "name": "gone",
                                                                               "removed_you": {"at": 1}}]

        def hello(pid, timeout=10.0):
            self.assertLessEqual(timeout, wordspage.REACH_WAIT)
            if pid == off:
                raise syncpeer.Unreachable("silence")
            return {}
        self.assertEqual(self.ask("GET", "/words/api/reach?code=it&gloss=en")[1]["partners"], [], "a computer asks nobody")
        with patch.object(syncpacks, "is_device", lambda: True), patch.object(syncpeer, "partners", lambda: parts), \
                patch.object(syncpeer, "hello", hello):
            st = self.ask("GET", "/words/api/state?code=de&gloss=en")[1]
            self.assertEqual(st["partners"], [{"id": on, "name": "laptop"}, {"id": off, "name": "office"}],
                             "the computers paired with it, never one that removed it")
            r = self.ask("GET", "/words/api/reach?code=de&gloss=en")[1]
            self.assertEqual([(p["name"], p["answers"]) for p in r["partners"]], [("laptop", True), ("office", False)])
        with patch.object(syncpacks, "is_device", lambda: True), patch.object(syncpeer, "partners", lambda: []):
            self.assertEqual(self.ask("GET", "/words/api/state?code=de&gloss=en")[1]["partners"], [], "none paired")

    def test_the_hub_on_a_device_says_which_pack_is_here_or_offered(self):
        # finding 2: a device's hub row says the pack is here, or which paired computer offers one
        import syncpacks
        self.assertNotIn("here", [L for L in self.ask("GET", "/words/api/overview")[1]["languages"]
                                  if L["code"] == "it"][0], "a computer's rows say nothing of it")
        offers = lambda code, gloss: [{"id": "a" * 32, "name": "laptop", "size": 92000}] if code == "de" else []
        with patch.object(syncpacks, "is_device", lambda: True), patch.object(syncpacks, "offers", offers):
            rows = {L["code"]: L.get("here") for L in self.ask("GET", "/words/api/overview")[1]["languages"]}
        self.assertEqual(rows["it"], {"pack": True})
        self.assertEqual(rows["de"], {"offered": "laptop", "size": 92000})
        self.assertIsNone(rows["fr"])

    def test_the_hub_says_a_pack_that_is_behind(self):
        # the phase-2 review's A 4: a pack built by older rules was said on its pair page only, never on the hub
        import wordjobs
        real = wordjobs.pack_state
        behind = lambda code, gloss, *a, **k: dict(real(code, gloss, *a, **k), state="behind", action="build") \
            if code == "it" else real(code, gloss, *a, **k)
        with patch.object(wordjobs, "pack_state", behind):
            rows = {L["code"]: L for L in self.ask("GET", "/words/api/overview")[1]["languages"]}
            if rows["it"]["pairs"]:
                self.assertEqual(rows["it"].get("here"), {"pack": True, "behind": "build"})
            import wordspage
            self.assertEqual(wordspage._here("it", "en", offers=False), {"pack": True, "behind": "build"})
            self.assertEqual(wordspage.gloss_state("it", "en", on_device=False)["say"],
                             "a pack is here, out of date: build it again")
            self.assertEqual(wordspage.gloss_state("it", "en", on_device=True)["say"], "a pack is here, out of date")
        self.assertEqual(wordspage._here("it", "en", offers=False), None, "an up-to-date pack is not said on a computer")

    def test_one_size_function_for_the_pair_page_and_the_reading_help(self):
        # finding 15: the pair's page and Settings -> Reading help draw a size with the same function
        import lookuppage
        page = self.ask("GET", "/words/it-en/")[1]
        self.assertIn(lookuppage.SIZE_JS.strip(), page)
        self.assertIn(lookuppage.SIZE_JS.strip(), lookuppage.ROW_JS)
        self.assertNotIn("1048576", lookuppage.ROW_JS + Path(ROOT / "lib" / "words.js").read_text(encoding="utf-8"),
                         "nothing counts in 2^20 bytes beside it")

    def test_the_pair_page_has_what_its_buttons_say_they_cost(self):
        # findings 6 and 14: "Get the sentences and build" carries the sentences' size; "Get the translation model"
        # always has one -- for a pair not measured yet, the range the measured models span
        import getmt
        st = self.ask("GET", "/words/api/state?code=it&gloss=en")[1]
        self.assertFalse(st["corpus"]["installed"])
        self.assertIn("download", st["corpus_plan"])
        m = wordspage.machine_state("de", "en")
        if m and not m["have"] and not (m["plan"] or {}).get("download"):
            self.assertEqual(m["range"], [min(getmt.MEASURED.values()), max(getmt.MEASURED.values())])

    def test_the_build_keeps_what_did_not_come_apart_with_its_reason(self):
        # finding 14: each missing thing said once, by the line of what the next build gets first
        self.assertEqual(wordspage._why_not("the dictionary could not be fetched (no network answered)", "the dictionary"),
                         "no network answered")
        self.assertEqual(wordspage._why_not("the frequency list could not be fetched", "the frequency list"),
                         "it could not be fetched")
        self.assertEqual(wordspage._why_not("its server said no", "the dictionary"), "its server said no")

    # ------------------------------------------------------------------ the gate
    def test_a_device_not_let_in_is_refused_and_one_let_in_studies(self):
        net = self.network
        lan = [patch.object(net, "where", lambda ip, doc=None: net.LAN),
               patch.object(net, "may_connect", lambda ip, doc=None: True),
               patch.object(net, "needs_code", lambda ip, doc=None: True)]
        for p in lan:
            p.start()
        try:
            with patch.object(net, "let_in", lambda *a, **k: False):
                st, r, _l = self.post("settings", changes={"new_per_day": 21})
                self.assertEqual(st, 403)
                self.assertIn("has not been let in", r["error"])
            with patch.object(net, "let_in", lambda *a, **k: True):
                self.assertEqual(self.post("settings", changes={"new_per_day": None})[0], 200)
                self.assertEqual(self.ask("GET", "/words/api/state?code=it&gloss=en")[0], 200)
        finally:
            for p in reversed(lan):
                p.stop()

    # ------------------------------------------------------------------ the hub
    def test_the_hub_has_eight_doors_and_the_words_door_counts_what_is_due(self):
        # eight since a0.8.7 (pages' f2e5dc6c: serve.py HUB_ORDER), the doors' block styled with its rows
        st, html, _l = self.ask("GET", "/")
        browser = html[html.index('class="hub-browser"'):html.index('class="hub-mobile"')]
        mobile = html[html.index('class="hub-mobile"'):]
        doors = re.search(r'<div class="doors"[^>]*>(.*?)\n  </div>\n  <div class="row2">', browser, re.S).group(1)
        self.assertEqual(re.findall(r'<a class="door" href="([^"]+)"', doors), ["/books/", "/youtube/", "/texts/", "/words/", "/dictionary/", "/studio/", "/exercises/", "/later/"])
        nav = re.search(r'<nav class="m-doors".*?</nav>', mobile, re.S).group(0)
        self.assertEqual(re.findall(r'<a class="m-door" href="([^"]+)"', nav), ["/books/", "/youtube/", "/texts/", "/words/", "/dictionary/", "/studio/", "/exercises/", "/later/"])
        self.assertIn('<template data-hub-count="nwdue"></template>', browser)
        self.assertIn('<template data-hub-count="nwdue"></template>', mobile)
        r = self.post("next", filter={})[1]
        self.post("answer", unit=r["unit"], reps=r["post"]["reps"], outcome=dict(r["post"], result="wrong"))
        due = self.wordstore.hub_counts("it", "en")["due"]
        self.assertGreaterEqual(due, 1)
        st, counts, _l = self.ask("GET", "/__hub/counts")
        m = re.fullmatch(r'<span class="tag" data-count-kind="due" data-counts="([^"]*)">([^<]*)</span>', counts["nwdue"])
        self.assertIsNotNone(m, counts["nwdue"])
        per = json.loads(m.group(1).replace("&quot;", '"'))
        self.assertEqual((m.group(2), per["it"], per["fa"]), ("%d due" % due, "%d due" % due, "0 due"))


class Solo(unittest.TestCase):
    """Sentences with no translation on the pages (the a0.8.0 improvements' 5.3 and 7.4): the pair's page names
    the source and how many words it helps, says when its sentences are of an older format, and a word's page
    shows such a sentence with no translation and where it came from."""

    def setUp(self):
        import corpus
        import wordpack
        import wordstore
        self.td = tempfile.TemporaryDirectory()
        tmp = Path(self.td.name)
        self.patches = [patch.object(corpus, "CORPUS_DIR", str(tmp / "corpus")),
                        patch.object(wordpack, "CORPUS_DIR", str(tmp / "corpus")),
                        patch.object(wordstore, "WORDS_DIR", str(tmp / "words"))]
        for p in self.patches:
            p.start()
        wordstore._PACKS.clear()
        self.corpus = corpus

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.td.cleanup()

    def test_the_pair_page_names_the_source_and_the_words_it_helps(self):
        H = wordspage.helps
        self.assertIn("sentences with no translation, shown with the dictionary's meaning (41 words had too few "
                      "translated ones)", H({"used": {"solo": 90}, "solo_words": 41}, "fa"))
        self.assertEqual(H({"used": {"solo": 0}, "solo_words": 0}, "fa"), [], "none used, none said")

    def test_sentences_of_an_older_format_are_said_so(self):
        import sqlite3
        self.assertEqual(wordspage.corpus_state("fa", "en"), {"installed": False})
        c = self.corpus.create(self.corpus.path_for("fa", "en"))
        c.execute("INSERT INTO meta VALUES ('solo', '120')")
        c.commit()
        c.close()
        st = wordspage.corpus_state("fa", "en")
        self.assertEqual((st["format"], st["old"], st["solo"]), (3, False, "120"))
        # format 2: the same tables less the sentences with no translation
        path = self.corpus.path_for("fa", "en")
        c = sqlite3.connect(path)
        c.executescript("DROP TABLE solo; DROP TABLE stok; DROP TABLE coll;")
        c.commit()
        c.close()
        os.utime(path, (time.time() + 5, time.time() + 5))
        st = wordspage.corpus_state("fa", "en")
        self.assertEqual((st["format"], st["old"]), (2, True))

    def test_a_words_page_shows_a_sentence_with_no_translation(self):
        import wordpack
        words_fixture.italian(wordpack.path_for("it", "en"), extra=words_fixture.solo_words()).close()
        page = wordspage.word_page("it", "en", "forno")
        self.assertEqual(page.count("data-no-translation"), 2)
        self.assertIn("A sentence a person wrote on Tatoeba, with no translation: the meaning shown is the "
                      "dictionary&#x27;s.", page)
        self.assertIn('href="https://tatoeba.org/sentences/show/7001"', page)
        self.assertIn("by lucia", page)
        self.assertIn("CC BY 2.0 FR", page)
        self.assertEqual(page.count("data-keep-ref="), 2)


class ExerciseView(unittest.TestCase):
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

    def test_the_line_before_and_after_the_answer(self):
        r = self.view(footnotes="[^o]: An example sentence. Wiktionary, tilo; CC BY-SA 4.0.\n"
                                "[^p]: Pictogram 2317. Pictograms author: Sergio Palao.",
                      footnotes_before="[^o]: An example sentence. Wiktionary; CC BY-SA 4.0.",
                      after={"picture": 2317}, self_rate=None)
        notes = re.search(r'<section class="footnotes">.*?</section>', r["html"], re.S).group(0)
        self.assertIn("Wiktionary; CC BY-SA 4.0", notes)
        self.assertNotIn("tilo", notes, "the entry's name waits for the answer")
        self.assertEqual(r["after"]["picture"], 2317)
        self.assertIn("Wiktionary, tilo", r["after"]["notes_html"])
        self.assertIn("Pictogram 2317", r["after"]["notes_html"], "the picture held back is credited after the answer")
        self.assertTrue(r["after"]["notes_html"].startswith('<section class="footnotes">'))
        self.assertEqual(r["footnotes_before"], "[^o]: An example sentence. Wiktionary; CC BY-SA 4.0.")

    def test_self_rate_passed_and_an_older_exercise_unchanged(self):
        self.assertEqual(self.view(form=2, self_rate="gap", footnotes="[^o]: x.")["self_rate"], "gap")
        r = self.view(footnotes="[^o]: Tatoeba #1.")
        self.assertEqual(r["after"], {"picture": None})
        self.assertIn("Tatoeba #1", r["html"])


class Lists(unittest.TestCase):
    def test_the_app_mode_lets_the_doors_pages_in(self):
        import appframe
        for p in ("/words/", "/words/it-en/", "/words/it-en/study", "/words/it-en/word/cane"):
            self.assertTrue(appframe.allowed(p), p)
        bar = (ROOT / "lib" / "appbar.js").read_text(encoding="utf-8")
        for kind in ("'words'", "'wordpair'", "'wordpage'", "'wordstudy'"):
            self.assertIn("[" + kind, bar)

    def test_the_door_glyph_is_a_word_of_the_nastaliq_font(self):
        import nastaliqwords
        self.assertIn("واژه‌ها", nastaliqwords.word_set())
        self.assertIn("واژه‌ها", nastaliqwords.font_words())


if __name__ == "__main__":
    unittest.main()
