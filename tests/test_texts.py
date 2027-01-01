# SPDX-License-Identifier: GPL-3.0-or-later
"""lib/texts.py (a0.8.7, part B; docs/texts.md): the cut a text gets -- the same door a new book's draft cuts by --
and the sentence hash the store and the Dictionary door share."""
import json
import os
import pathlib
import shutil
import sys
import tempfile
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))

import draft    # noqa: E402
import tasks    # noqa: E402
import texts    # noqa: E402
import glossjob  # noqa: E402
# how long glossing took is kept in config/glosspace.json (a0.8.7): this module glosses, so its own temporary file
import modtemp                     # noqa: E402  its own stores, removed when it ends
glossjob.PACE_STORE = os.path.join(modtemp.folder("parseh-pace-"), "glosspace.json")
# the tasks it starts are kept in a folder of its own for the whole module: setUp points tasks.STORE per test and
# tearDown puts THIS back, so a job still writing its last line after a test lands here, never in the checkout's
# config/tasks/ (a0.8.7: records of 12-23 to 12-25 were found there)
tasks.STORE = os.path.join(modtemp.folder("parseh-tasks-"), "tasks")


class Cut(unittest.TestCase):
    def test_paragraphs_and_sentences_are_the_drafts(self):
        t = "Sono qui. Tu dove sei?\n\nDomani vado a Roma."
        self.assertEqual(texts.split(t), [["Sono qui.", "Tu dove sei?"], ["Domani vado a Roma."]])

    def test_an_abbreviation_is_the_texts_own_languages(self):
        """Hz. is a title in Turkish and a unit in English: each text is cut by its own language's words."""
        en, tr = "It hums at 50 Hz. The end.", "Burada Hz. Ali var. Son."
        self.assertEqual(texts.split(en, "en"), [["It hums at 50 Hz.", "The end."]])
        self.assertEqual(texts.split(tr, "tr"), [["Burada Hz. Ali var.", "Son."]])
        for code, t, want in (("en", en, 2), ("tr", tr, 2)):
            self.assertEqual(len(texts.text_sentences({"code": code, "gloss": "it", "text": t})), want)
            self.assertEqual([len(p) for p in texts._paras(t, code, "it", None)], [want])
        self.assertEqual(texts._title(tr, "tr"), tr)


    def test_chunks_go_through_the_drafts_own_cut_by_sense_groups(self):
        seen = []

        def cut(texts_, code, how, variety=None):
            seen.append((list(texts_), code, how, variety))
            return [[t] for t in texts_]
        with mock.patch.object(draft, "_cut_all", cut):
            got = texts.chunks(["Sono qui."], "it")
            texts.chunks(["ازيك"], "ar", variety="egy")
        self.assertEqual(got, [["Sono qui."]])
        self.assertEqual(seen[0][1:], ("it", "phrase", None))
        self.assertEqual(seen[1][1:], ("ar", "phrase", "egy"), "a variety is cut by its own lists, as a book is")

    def test_a_real_cut_reproduces_the_sentence(self):
        s = "Domani mattina vado al mercato con mia sorella."
        got = texts.chunks([s], "it")[0]
        self.assertEqual(" ".join(got).split(), s.split())


class Guess(unittest.TestCase):
    """The language guessed when a text is pasted: always shown and changeable, so a guess, never a verdict."""

    def test_every_language_of_the_registry_by_a_sentence_of_its_own(self):
        said = {"fa": "من امروز به بازار رفتم و یک کتاب خریدم.", "ar": "ذهبت اليوم إلى السوق واشتريت كتابا.",
                "hi": "मैं आज बाज़ार गया और एक किताब खरीदी।", "ja": "今日は市場に行って本を買いました。",
                "zh": "我今天去市场买了一本书。", "en": "Today I went to the market and bought a book.",
                "it": "Oggi sono andato al mercato e ho comprato un libro.",
                "fr": "Aujourd'hui je suis allé au marché et j'ai acheté un livre.",
                "de": "Heute bin ich auf den Markt gegangen und habe ein Buch gekauft.",
                "es": "Hoy fui al mercado y compré un libro para mi hermana.",
                "ca": "Avui he anat al mercat i he comprat un llibre per a la meva germana.",
                "tr": "Bugün pazara gittim ve bir kitap aldım."}
        import languages
        self.assertEqual(sorted(said), sorted(L.code for L in languages.LANGS.values()), "one for each")
        for code, text in said.items():
            self.assertEqual(texts.guess(text), code, text)

    def test_nothing_to_go_by_is_no_guess(self):
        self.assertIsNone(texts.guess("12 345 !"))


class Hash(unittest.TestCase):
    def test_spaces_do_not_count_and_the_pair_does(self):
        a = texts.sentence_hash("fa", "en", "  سلام   دنیا ")
        self.assertEqual(a, texts.sentence_hash("fa", "en", "سلام دنیا"))
        self.assertEqual(len(a), 20)
        self.assertNotEqual(a, texts.sentence_hash("fa", "it", "سلام دنیا"))


class Tree(unittest.TestCase):
    """The texts and the sentence store in a temporary tree."""

    def setUp(self):
        self.td = tempfile.mkdtemp(prefix="parseh-texts-")
        self.addCleanup(shutil.rmtree, self.td, True)
        old = (texts.STORE, tasks.STORE)
        texts.STORE = os.path.join(self.td, "texts")
        tasks.STORE = os.path.join(self.td, "tasks")
        self.addCleanup(lambda: (setattr(texts, "STORE", old[0]), setattr(tasks, "STORE", old[1])))


class Store(Tree):
    """The texts and the sentence store (docs/texts.md)."""

    def test_a_text_is_one_small_file_of_sentence_hashes(self):
        t = texts.new_text("Sono qui. Tu dove sei?\n\nDomani vado a Roma.", "it", "en")
        p = os.path.join(texts.STORE, "italian", t["id"] + ".json")
        self.assertTrue(os.path.isfile(p))
        with open(p, encoding="utf-8") as f:
            on_disk = json.load(f)
        self.assertEqual(on_disk["paras"], [[texts.sentence_hash("it", "en", "Sono qui."),
                                             texts.sentence_hash("it", "en", "Tu dove sei?")],
                                            [texts.sentence_hash("it", "en", "Domani vado a Roma.")]])
        self.assertEqual(on_disk["title"], "Sono qui. Tu dove sei?")
        self.assertNotIn("chunks", json.dumps(on_disk), "nothing glossed is in the text's file")
        self.assertEqual([x["id"] for x in texts.list_texts()], [t["id"]])
        v = texts.new_text("ازيك يا صاحبي.", "ar", "en", variety="egy")
        self.assertTrue(os.path.isfile(os.path.join(texts.STORE, "arabic-egy", v["id"] + ".json")))
        self.assertEqual(v["paras"][0], [texts.sentence_hash("ar.egy", "en", "ازيك يا صاحبي.")])

    def test_a_translation_and_a_gloss_keep_each_other_and_a_persons_record_stays(self):
        s = "Sono qui."
        t = texts.new_text(s, "it", "en")
        texts.keep_sentence("it", "en", s, {"translation": {"text": "I am here.", "by": "opus-mt"}}, "dictionary:x:1")
        r = texts.sentence("it", "en", s)
        self.assertEqual((r["chunks"], r["translation"]["text"]), ([], "I am here."))
        texts.keep_sentence("it", "en", s, {"chunks": [{"fa": s, "en": "I am here"}], "by": "parseh"}, "text:italian/a")
        r = texts.sentence("it", "en", s)
        self.assertEqual((r["chunks"][0]["en"], r["translation"]["text"]), ("I am here", "I am here."))
        texts.keep_sentence("it", "en", s, {"chunks": [{"fa": s, "en": "here I am"}], "by": "person"}, "text:italian/a")
        texts.keep_sentence("it", "en", s, {"chunks": [{"fa": s, "en": "machine"}], "by": "parseh"}, "text:italian/a")
        self.assertEqual(texts.sentence("it", "en", s)["chunks"][0]["en"], "here I am",
                         "a person's record is never written over by Parseh")
        self.assertEqual(sorted(texts.sources("it", "en", texts.sentence_hash("it", "en", s))),
                         ["dictionary:x:1", "text:italian/" + t["id"]])

    def test_the_tidy_up_removes_a_sentence_no_source_named_for_thirty_days(self):
        t = texts.new_text("Sono qui. Tu dove sei?", "it", "en")
        for s in ("Sono qui.", "Tu dove sei?", "Ciao."):
            texts.keep_sentence("it", "en", s, {"chunks": [{"fa": s, "en": "x"}], "by": "parseh"},
                                "text:italian/" + t["id"])
        texts.name_sentences("it", "en", [texts.sentence_hash("it", "en", "Ciao.")], "dictionary:it.wikt:9")
        now = time.time()
        texts.delete_text("italian", t["id"])
        self.assertEqual(texts.tidy(now), [], "the first tidy-up only notes since when nothing names them")
        self.assertEqual(texts.tidy(now + 29 * 86400), [])
        gone = texts.tidy(now + 31 * 86400)
        self.assertEqual(sorted(gone), sorted(["it-en/" + texts.sentence_hash("it", "en", x)
                                               for x in ("Sono qui.", "Tu dove sei?")]))
        self.assertIsNotNone(texts.sentence("it", "en", "Ciao."), "a sentence an entry still names stays")
        texts.unname("it", "en", "dictionary:it.wikt:9")
        texts.tidy(now + 32 * 86400)
        self.assertIsNotNone(texts.sentence("it", "en", "Ciao."), "unnamed today: thirty days from now")

    def test_sentences_are_glossed_here_one_at_a_time_cut_by_the_one_door_and_stamped(self):
        import glossing
        import glossjob
        calls = []

        def gloss_units(code, gloss, units, variety=None, context=None, say=None, cancel=None, levels=None):
            calls.append([u["sentence"] for u in units])
            return [{"key": u["key"], "address": u["address"], "words": [],
                     "chunks": [{"j": c["j"], "fa": c["fa"], "tr": "", "voc": "", "en": "g:" + c["fa"],
                                 "evidence": {"v": 1, "words": [], "en": {"from": "composed"}}}
                                for c in u["chunks"]]} for u in units]
        texts.keep_sentence("it", "en", "Già qui.", {"chunks": [{"fa": "Già qui.", "en": "old"}], "by": "parseh"}, "x")
        cut = lambda ss, code, variety=None: [s.split(" ") for s in ss]          # noqa: E731
        with mock.patch.object(glossing, "gloss_units", gloss_units), \
                mock.patch.object(glossing, "_levels", lambda *a: (None, {"dictionary"})), \
                mock.patch.object(glossjob, "installed", lambda *a, **k: {"can": True}), \
                mock.patch.object(texts, "chunks", cut), \
                mock.patch.object(texts, "_translation", lambda code, gloss, s: None), \
                mock.patch.object(texts, "_stamp", lambda code, gloss, variety: "S1"):
            tid = texts.gloss_sentences("it", "en", ["Sono qui.", "Già qui.", "Tu dove sei?"], "dictionary:e:1")
            end = time.time() + 120
            while (tasks.get(tid) or {}).get("state") not in ("done", "failed", "stopped") and time.time() < end:
                time.sleep(0.05)
        self.assertEqual(tasks.get(tid)["state"], "done", tasks.get(tid))
        self.assertEqual(calls, [["Sono qui."], ["Tu dove sei?"]], "one sentence a call; those kept are not asked")
        r = texts.sentence("it", "en", "Tu dove sei?")
        self.assertEqual([c["fa"] for c in r["chunks"]], ["Tu", "dove", "sei?"])
        self.assertEqual(r["chunks"][2]["en"], "g:sei?")
        self.assertEqual(r["made"], {"levels": ["dictionary"], "line": r["made"]["line"], "sources": "S1"})
        self.assertEqual(r["by"], "parseh")
        self.assertIn("dictionary:e:1", texts.sources("it", "en", texts.sentence_hash("it", "en", "Già qui.")))


class Job(Tree):
    """The gloss job's two surfaces of part B (lib/syncjobs.py, docs/sync.md): a text by its unit, sentences with a
    source; both glossed into this computer's store by gloss_sentences."""

    def test_a_text_and_sentences_are_glossed_into_the_store(self):
        import syncjobs
        import syncunits
        was = dict(syncunits.SHELVES)
        self.addCleanup(lambda: (syncunits.SHELVES.clear(), syncunits.SHELVES.update(was)))
        syncunits.SHELVES["texts"] = texts.STORE
        asked = []

        def gloss_sentences(code, gloss, sentences, source, variety=None, again=False):
            asked.append((code, gloss, list(sentences), source, variety))
            return None
        t = texts.new_text("Sono qui. Tu dove sei?", "it", "en")
        said = []
        with mock.patch.object(texts, "gloss_sentences", gloss_sentences):
            got = syncjobs._run_gloss({"unit": "text:italian/" + t["id"], "args": {"surface": "text"}}, said.append)
            self.assertEqual(got["result"]["total"], 2)
            syncjobs._run_gloss({"unit": None, "args": {"surface": "sentences", "code": "fa", "gloss": "en",
                                                        "sentences": ["سلام."], "source": "dictionary:fa.wikt:7"}},
                                said.append)
        self.assertEqual(asked, [("it", "en", ["Sono qui.", "Tu dove sei?"], "text:italian/" + t["id"], None),
                                 ("fa", "en", ["سلام."], "dictionary:fa.wikt:7", None)])
        self.assertTrue(syncjobs._need_gloss({"gloss": {"fa-en": ["dictionary"]}},
                                             {"surface": "sentences", "code": "fa", "gloss": "en"}))
        self.assertFalse(syncjobs._need_gloss({"gloss": {"fa-en": ["dictionary"]}},
                                              {"surface": "sentences", "code": "it", "gloss": "en"}))


class Doors(Tree):
    """lib/textspage.py's doors, with a stand-in handler: a computer glosses here, a device lends the gloss job."""

    class H:
        def __init__(self, body=None, path="/texts/api/list"):
            self.body, self.path, self.sent = body or {}, path, None

        def _json_body(self):
            return self.body

        def send_json(self, obj, code=200):
            self.sent = (code, obj)

        def send_html(self, text, code=200):
            self.sent = (code, text)

        def _method_not_allowed(self):
            self.sent = (405, None)

        def _not_found(self, msg=""):
            self.sent = (404, msg)

    def call(self, method, what, body=None, lend=None, q=""):
        import textspage
        h = self.H(body, "/texts/api/%s%s" % (what, q))
        textspage.route(h, method, "/texts/api/" + what, lend=lend)
        return h.sent

    def test_new_list_gloss_here_and_delete(self):
        import textspage
        code, got = self.call("POST", "new", {"text": "Sono qui. Tu dove sei?"})
        self.assertEqual((code, got["text"]["code"], got["text"]["folder"]), (200, "it", "italian"),
                         "no language said: the guess")
        t = got["text"]
        self.assertEqual(self.call("GET", "list")[1]["texts"][0]["count"], 2)
        with mock.patch.object(textspage, "_app", lambda: False), \
                mock.patch.object(texts, "gloss_sentences", lambda *a, **k: "tid1"):
            self.assertEqual(self.call("POST", "gloss", {"folder": "italian", "id": t["id"]})[1]["task"], "tid1")
        self.assertTrue(self.call("POST", "delete", {"folder": "italian", "id": t["id"]})[1]["ok"])
        self.assertEqual(self.call("GET", "list")[1]["texts"], [])

    def test_a_device_lends_the_gloss_job_for_the_text(self):
        import textspage
        t = texts.new_text("سلام دوست من.", "fa", "en")
        lent = []

        def lend(kind, args, why, title, unit, body):
            lent.append((kind, args, unit))
            return "lent"
        with mock.patch.object(textspage, "_app", lambda: True):
            self.call("POST", "gloss", {"folder": "persian", "id": t["id"]}, lend=lend)
        self.assertEqual(lent, [("gloss", {"surface": "text", "code": "fa", "gloss": "en", "variety": None},
                                 "text:persian/" + t["id"])])

    def test_gloss_again_where_this_install_could_do_better(self):
        rec = {"chunks": [{"fa": "x"}], "by": "parseh", "made": {"levels": ["dictionary"], "sources": "S1"}}
        b = lambda r, levels, stamp, can=True: texts.better("fa", "en", r, now=(levels, stamp, can))
        self.assertEqual(b(rec, ["dictionary", "translator"], "S1"), ["a translator, installed since it was glossed"])
        self.assertEqual(b(rec, ["dictionary"], "S2"), ["the dictionaries changed"])
        self.assertEqual(b(rec, ["dictionary"], "S1"), [])
        self.assertEqual(b({"chunks": [{"fa": "x"}], "by": "parseh"}, ["dictionary"], "S1"), ["glossed by an older Parseh"])
        self.assertEqual(b(dict(rec, by="person"), ["dictionary", "translator"], "S2"), [], "a person's: never again")
        self.assertEqual(b(rec, ["dictionary", "translator"], "S2", can=False), [], "a pair it cannot gloss here")

    def test_again_glosses_parsehs_sentences_anew_and_never_a_persons(self):
        done = []
        texts.keep_sentence("fa", "en", "یک.", {"chunks": [{"fa": "یک.", "en": "one"}], "by": "parseh"}, "t:a")
        texts.keep_sentence("fa", "en", "دو.", {"chunks": [{"fa": "دو.", "en": "two!"}], "by": "person"}, "t:a")
        with mock.patch.object(texts.tasks, "start", lambda kind, line, work, resume=None, **k: done.append(resume) or "T"), \
                mock.patch("glossjob.installed", lambda *a, **k: {"can": True}):
            self.assertIsNone(texts.gloss_sentences("fa", "en", ["یک.", "دو."], "t:a"), "both glossed: nothing to do")
            self.assertEqual(texts.gloss_sentences("fa", "en", ["یک.", "دو."], "t:a", again=True), "T")
        self.assertTrue(done[0]["again"])
        self.assertEqual([x for x in done[0]["sentences"] if texts._wanted(texts.sentence("fa", "en", x), True)], ["یک."])


class KeptByTheSplitBefore(Tree):
    """A text glossed by a0.8.10, which ended a sentence at «z.B.»: its gloss, and a correction in it, are still shown."""
    TEXT = "Er mag Städte, z.B. Berlin. Er lacht."
    BEFORE, TODAY = ["Er mag Städte, z.B.", "Berlin.", "Er lacht."], ["Er mag Städte, z.B. Berlin.", "Er lacht."]

    H, call = Doors.H, Doors.call

    def setUp(self):
        super().setUp()
        import textspage
        self.t = texts.new_text(self.TEXT, "de", "en")
        for m in (mock.patch.object(textspage, "_app", lambda: False),
                  mock.patch.object(texts, "here", lambda c, g, v=None: (["dictionary"], "S1", True))):
            m.start()
            self.addCleanup(m.stop)

    def keep(self, *sentences, by="parseh", **chunk):
        for x in sentences:
            texts.keep_sentence("de", "en", x, {"chunks": [dict({"fa": x, "en": "<%s>" % x}, **chunk)], "by": by,
                                                "made": {"levels": ["dictionary"], "sources": "S1"}}, None)

    def view(self):
        got = self.call("GET", "text", q="?folder=german&id=" + self.t["id"])[1]
        row = self.call("GET", "list")[1]["texts"][0]
        self.assertEqual((row["glossed"], row["count"]), (got["glossed"], got["count"]), "the shelf and the text's page")
        return [x["s"] for para in got["paras"] for x in para], got["glossed"], got["again"]

    def press(self, again):
        asked = []
        with mock.patch.object(texts, "gloss_sentences", lambda c, g, ss, *a, **k: asked.append(ss) or "T"):
            self.call("POST", "gloss", {"folder": "german", "id": self.t["id"], "again": again})
        return asked[0]

    def files(self):
        return {p: p.read_bytes() for p in pathlib.Path(texts.STORE).rglob("*") if p.is_file()}

    def test_it_is_shown_whole_and_gloss_again_cuts_it_as_today(self):
        self.assertEqual(texts.split(self.TEXT, "de"), [self.TODAY])
        self.assertEqual(texts.split_before(self.TEXT), [self.BEFORE])
        self.keep(*self.BEFORE[1:])
        self.assertEqual(self.view(), (self.TODAY, 1, 0), "one sentence of the old split is not glossed: today's split")
        self.keep(self.BEFORE[0])
        was = self.files()
        self.assertEqual(self.view(), (self.BEFORE, 3, 2), "all of the old split is glossed, and two are cut better now")
        self.assertEqual(self.press(False), self.BEFORE, "nothing is left to gloss")
        self.assertEqual(self.press(True), self.TODAY[:1])
        self.assertEqual(self.files(), was, "looking writes nothing")
        self.keep(self.TODAY[0])
        self.assertEqual(self.view(), (self.TODAY, 2, 0))

    def test_a_correction_in_it_is_never_put_out_of_view(self):
        for how in ({"by": "person"}, {"reviewed": {"by": "an AI assistant", "outcome": "changed"}}):
            self.keep(*self.BEFORE)
            self.keep(self.BEFORE[2], **how)            # the same sentence in both splits: it stays, whichever is shown
            self.assertEqual(self.view(), (self.BEFORE, 3, 2))
            self.assertEqual(self.press(True), self.TODAY[:1])
            self.keep(self.BEFORE[0], **how)            # a sentence today's split does not have
            self.assertEqual(self.view(), (self.BEFORE, 3, 0), "Gloss again is not offered: it would hide the correction")
            self.assertEqual(self.press(True), [])
            with mock.patch.object(texts, "here", lambda c, g, v=None: (["dictionary"], "S2", True)):
                self.assertEqual(self.press(True), self.BEFORE[1:2], "the others, where a dictionary changed, as they are cut")
            self.keep(self.TODAY[0])                    # glossed for another text that has it
            self.assertEqual(self.view()[0], self.BEFORE)
            shutil.rmtree(os.path.join(texts.STORE, "sentences"))

    def test_the_tidy_up_keeps_what_either_split_names(self):
        self.keep(*self.BEFORE + self.TODAY)
        for paras in (self.BEFORE, self.TODAY):         # the file keeps the split of the day it was written
            rec = dict(texts.read_text("german", self.t["id"]), paras=[[texts.sentence_hash("de", "en", x) for x in paras]])
            texts._write(os.path.join(texts.STORE, "german", self.t["id"] + ".json"), rec)
            texts.tidy(1000.0)
            self.assertEqual(texts.tidy(1000.0 + 40 * 86400), [])
            for x in self.BEFORE + self.TODAY:
                self.assertEqual(texts.sources("de", "en", texts.sentence_hash("de", "en", x)), ["text:german/" + self.t["id"]])

    def test_a_job_and_a_review_read_the_sentences_shown(self):
        import glossreview
        import syncjobs
        import syncunits
        self.keep(*self.BEFORE)
        asked = []
        with mock.patch.dict(syncunits.SHELVES, {"texts": texts.STORE}), \
                mock.patch.object(texts, "gloss_sentences", lambda c, g, ss, *a, **k: asked.append(ss)):
            for again in (False, True):
                syncjobs._run_gloss({"unit": "text:german/" + self.t["id"], "args": {"surface": "text", "again": again}},
                                    lambda line: None)
        self.assertEqual(asked, [self.BEFORE, self.TODAY])
        where = "german/" + self.t["id"]
        self.assertEqual([u["s"] for u in glossreview._text_units(where)[0]], self.BEFORE)
        self.assertEqual(len(glossreview.stored_records("text", where)), 3)


class ChunkWords(unittest.TestCase):
    def test_a_chunk_is_its_words_as_the_look_up_divides_it(self):
        from unittest import mock
        import textspage
        with mock.patch("lookup.look_up", lambda code, text, variety=None: {"words": [{"word": "نمی سوزانند"}]}):
            self.assertEqual(textspage.chunk_words("fa", "نمی سوزانند."), ["نمی سوزانند"])
        with mock.patch("lookup.look_up", lambda code, text, variety=None: None):      # no dictionary here
            self.assertEqual(textspage.chunk_words("it", "Il gatto — dorme."), ["Il", "gatto", "dorme"])
            self.assertEqual(textspage.chunk_words("ja", "本を読む"), ["本を読む"])


if __name__ == "__main__":
    unittest.main()
