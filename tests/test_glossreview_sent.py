# SPDX-License-Identifier: GPL-3.0-or-later
"""THE REVIEW BY AN AI ASSISTANT, ASKED FROM A DEVICE (a0.8.7, the owner's order of 2026-12-27; lib/syncjobs.py's job
"review", serve.py _review_sent): the paired computer makes the folder and takes the answers in, one job for a text,
an entry, a book and a video; an entry the computer does not have is reviewed by the sentences the job brings.  The
fixtures are tests/test_glossreview.py's.  Between two real installs: tests/test_glossreview_e2e.py."""
import json
import os
import shutil
import unittest
from unittest import mock

import dictdoor
import glossreview
import network
import serve
import syncjobs
import test_glossreview as R
import texts

JOB = {"id": "j1", "unit": None}
INFO = "Disciplina che studia i calcolatori."


def rebuilt(d, casa=None, example="Torno a casa."):
    """The Italian Wiktionary of ANOTHER BUILD in the folder `d`: row 1 is informatica, where the fixture's row 1 is casa;
    casa is row 2 with the definition `casa`, or not there."""
    import dictdoor_harness
    import owndict
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "it.own.wiktionary.db")
    if os.path.exists(p):
        os.remove(p)
    w = owndict.Writer(p, "it")
    w.add({"word": "informatica", "pos": "noun", "page": "informatica", "senses": [{"gloss": INFO}]})
    if casa:
        w.add({"word": "casa", "pos": "noun", "page": "casa", "senses": [{"gloss": casa, "examples": [{"text": example}]}]})
    w.close(dictdoor_harness._meta("it.wiktionary", "Italian Wiktionary"))


def gloss_informatica(eid):
    """Its one sentence glossed in texts.STORE, its second chunk doubtful."""
    return texts.keep_sentence("it", "en", INFO, {"chunks": [
        {"fa": "Disciplina che studia", "en": "a discipline that studies"},
        {"fa": "i calcolatori.", "en": "the reckoners", "doubt": R.D.doubt(silent=True)}],
        "by": "parseh", "made": {"levels": ["dictionary"]}}, "dictionary:%s" % eid)


def run(**args):
    unit = args.pop("unit", None)
    got = syncjobs._run_review({"id": "j1", "unit": unit, "args": args}, lambda s: None)
    return got["result"]


class Text(R.Text):
    def test_the_computer_prepares_and_takes_in(self):
        unit = "text:" + self.where
        r = run(surface="text", do="prepare", unit=unit, count=5)
        self.assertTrue(os.path.isfile(os.path.join(r["folder"], "chunks.jsonl")))
        self.assertIn(r["folder"], r["request"])
        self.assertEqual((r["chunks"], r["part"]), (1, "the whole text"))
        line = json.loads(open(os.path.join(r["folder"], "chunks.jsonl"), encoding="utf-8").readline())
        with self.assertRaisesRegex(syncjobs.JobFailed, "has not written its answers yet"):
            run(surface="text", do="take", unit=unit)
        R.answers(("text", self.where), [{"id": line["id"], "fa": "dorme.", "en": "sleeps", "class": "free"}])
        with self.assertRaisesRegex(syncjobs.JobFailed, "not taken in yet"):
            run(surface="text", do="prepare", unit=unit, count=5)
        r = run(surface="text", do="take", unit=unit)
        self.assertEqual([c["after"] for c in r["changed"]], [{"en": "sleeps"}])
        self.assertEqual(texts.sentence("it", "en", "Il gatto dorme.")["chunks"][1]["en"], "sleeps")

    def test_glosses_that_have_not_arrived_are_said(self):
        with mock.patch.object(texts, "sentence", return_value=None):
            with self.assertRaisesRegex(syncjobs.JobFailed, "have not reached .* yet"):
                run(surface="text", do="prepare", unit="text:" + self.where, count=5)

    def test_the_job_brings_the_glosses_this_computer_has_not(self):
        _g, lent = DeviceDoor.ask(self, "prepare", {"send_to": "p", "count": 5})
        recs = lent[0][1]["records"]
        self.assertIn(texts.sentence("it", "en", "Il gatto dorme."), recs)
        self.assertNotIn("records", DeviceDoor.ask(self, "take", {"send_to": "p"})[1][0][1])
        # the computer: the text's own file alone, none of its sentences
        there = os.path.join(self.td, "computer")
        shutil.copytree(texts.STORE, there, ignore=shutil.ignore_patterns("sentences"))
        with mock.patch.object(texts, "STORE", there):
            with self.assertRaisesRegex(syncjobs.JobFailed, "have not reached .* yet"):     # an older device's job
                run(surface="text", do="prepare", unit="text:" + self.where, count=5)
            self.assertEqual(run(surface="text", do="prepare", unit="text:" + self.where, count=5, records=recs)["chunks"], 1)
            for x in recs:
                self.assertEqual(texts.sentence("it", "en", x["s"]), x, "not the device's record as it is")
            texts.keep_sentence("it", "en", "Il gatto dorme.", {"chunks": [{"fa": "Il gatto dorme.", "en": "mine"}], "by": "person"}, "")
            glossreview.keep_records("text", self.where, recs)
            self.assertEqual(texts.sentence("it", "en", "Il gatto dorme.")["chunks"][0]["en"], "mine")


class Entry(R.Entry):
    def answer(self, folder):
        with open(os.path.join(folder, "chunks.jsonl"), encoding="utf-8") as f:
            line = json.loads(f.readline())
        with open(os.path.join(folder, "answers.jsonl"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"id": line["id"], "fa": line["fa"], "en": "meant to be lived in", "class": "free"}) + "\n")
        return line["fa"]

    def computer(self, casa=None):
        """What the device sends of casa; then this process is the computer: another build of the dictionary, no gloss."""
        job = {"surface": "entry", "where": self.where, "count": 5, "headword": glossreview.entry_headword(self.where),
               "sentences": glossreview.entry_sentences(self.where),
               "records": glossreview.stored_records("entry", self.where)}
        self.assertEqual(job["headword"], "casa")
        import lookup
        rebuilt(os.path.join(self.td, "computer", "dict"), casa)
        for mod, name, val in ((lookup, "DICT_DIR", "dict"), (texts, "STORE", "texts")):
            p = mock.patch.object(mod, name, os.path.join(self.td, "computer", val))
            p.start()
            self.addCleanup(p.stop)
        self.assertEqual(dictdoor.any_entry("it", self.eid)["headword"], "informatica", "the row is not another word's")
        return job

    def there(self, job):
        """The job's review prepared and its answer taken in -> the folder; casa's gloss is the one corrected."""
        r = run(do="prepare", **job)
        self.assertEqual(self.answer(r["folder"]), "destinato ad abitazione.")
        self.assertEqual(len(run(do="take", **job)["changed"]), 1)
        self.assertEqual(texts.sentence("it", "en", "Edificio destinato ad abitazione.")["chunks"][1]["en"],
                         "meant to be lived in")
        return r["folder"]

    def test_another_word_in_that_row(self):
        job = self.computer()
        self.assertNotEqual(self.there(job), glossreview.folder_of("entry", self.where))
        self.assertIsNone(texts.sentence("it", "en", INFO))
        self.assertEqual(glossreview.state("entry", self.where)["applied"], [], "casa's change listed on informatica's page")
        self.assertNotIn("dictionary:%s" % self.eid, texts._index("it", "en")["sources"])

    def test_another_word_in_that_row_with_a_review_of_its_own(self):
        job = self.computer()
        was = gloss_informatica(self.eid)
        own = glossreview.prepare("entry", self.where, count=5)["folder"]
        self.assertEqual(self.answer(own), "i calcolatori.")        # its answers wait, not taken in yet
        self.there(job)
        self.assertEqual(texts.sentence("it", "en", INFO), was, "the computer's own word was written")
        st = glossreview.state("entry", self.where)
        self.assertEqual((st["asked"], st["waiting"], st["applied"]), (1, 1, []))
        self.assertEqual([x["fa"] for x in glossreview.take("entry", self.where)["changed"]], ["i calcolatori."])

    def test_the_same_entry_in_another_row_is_that_one(self):
        job = self.computer("Edificio destinato ad abitazione.")
        row = next(x["id"] for x in dictdoor.search("it", "casa")["groups"][0]["entries"])
        self.assertNotEqual(row, self.eid)
        self.assertEqual(self.there(job), glossreview.folder_of("entry", "it/en/" + row))
        n, = [x["n"] for x in glossreview.state("entry", "it/en/" + row)["applied"]]
        glossreview.take_back("entry", "it/en/" + row, n)           # casa's own page there takes it back

    def test_the_same_word_with_another_text_is_not_that_entry(self):
        job = self.computer("Edificio per abitare.")
        folder = self.there(job)
        row = "it/en/" + dictdoor.search("it", "casa")["groups"][0]["entries"][0]["id"]
        self.assertNotEqual(folder, glossreview.folder_of("entry", row))
        self.assertEqual(glossreview.state("entry", row)["applied"], [], "a change of a text this entry has not")

    def test_an_older_device_sends_no_headword(self):
        job = self.computer("Edificio destinato ad abitazione.")
        job.pop("headword")
        folder = self.there(job)
        row = "it/en/" + dictdoor.search("it", "casa")["groups"][0]["entries"][0]["id"]
        self.assertEqual(folder, glossreview.folder_of("entry", row), "casa's page there does not find it by its sentences")
        self.assertEqual(glossreview.state("entry", self.where)["applied"], [])

    def test_a_job_never_names_a_path(self):
        for name in ("../x", "entry-/../x", "text-abc", ""):
            with self.assertRaisesRegex(syncjobs.JobFailed, "no such entry"):
                run(surface="entry", do="prepare", where="it/en/sent." + name, count=5)

    def test_the_same_entry_in_the_same_row_is_the_computer_s_own(self):
        r = run(surface="entry", do="prepare", where=self.where, count=5, headword="casa",
                sentences=glossreview.entry_sentences(self.where))
        self.assertEqual(r["folder"], glossreview.folder_of("entry", self.where))

    def test_the_answers_are_taken_in_where_the_folder_was_prepared(self):
        job = self.computer()
        r = run(do="prepare", **job)
        self.answer(r["folder"])
        rebuilt(os.path.join(self.td, "computer", "dict"), "Edificio destinato ad abitazione.")     # it has casa now
        self.assertEqual(len(run(do="take", **job)["changed"]), 1)

    def test_a_dictionary_given_whole_is_refused_there_too(self):
        import owndict
        job = self.computer()
        with mock.patch.object(owndict, "whole_only", return_value=True):
            with self.assertRaisesRegex(syncjobs.JobFailed, "given whole"):
                run(do="prepare", **job)

    def test_an_entry_the_computer_does_not_have(self):
        sents = glossreview.entry_sentences(self.where)
        with mock.patch.object(dictdoor, "any_entry", return_value=None):
            with self.assertRaisesRegex(syncjobs.JobFailed, "no such entry"):
                run(surface="entry", do="prepare", where=self.where, count=5)
            r = run(surface="entry", do="prepare", where=self.where, count=5, sentences=sents)
            self.answer(r["folder"])
            self.assertEqual(len(run(surface="entry", do="take", where=self.where, sentences=sents)["changed"]), 1)
        self.assertEqual(texts.sentence("it", "en", "Edificio destinato ad abitazione.")["chunks"][1]["en"],
                         "meant to be lived in")

    def test_the_job_brings_the_glosses_this_computer_has_not(self):
        sents, recs = glossreview.entry_sentences(self.where), glossreview.stored_records("entry", self.where)
        self.assertEqual(len(recs), 2)
        with mock.patch.object(texts, "STORE", os.path.join(self.td, "computer")):
            with self.assertRaisesRegex(syncjobs.JobFailed, "have not reached .* yet"):     # an older device's job
                run(surface="entry", do="prepare", where=self.where, count=5, sentences=sents)
            r = run(surface="entry", do="prepare", where=self.where, count=5, sentences=sents,
                    records=recs + [None, {"s": "x"}, {"s": 3, "chunks": [{}]}, {"s": "y", "chunks": "z"}])
            self.assertEqual(r["chunks"], 1)
            for x in recs:
                self.assertEqual(texts.sentence("it", "en", x["s"]), x, "not the device's record as it is")
            # what this computer has is never written over
            texts.keep_sentence("it", "en", "Torno a casa.", {"chunks": [{"fa": "Torno a casa.", "en": "mine"}], "by": "person"}, "")
            glossreview.keep_records("entry", self.where, recs)
            self.assertEqual(texts.sentence("it", "en", "Torno a casa.")["chunks"][0]["en"], "mine")

    def test_the_job_says_which_entry(self):
        for what in ("prepare", "take"):
            _g, lent = DeviceDoor.ask(self, what, {"send_to": "p", "count": 5}, surface="entry", where=self.where)
            self.assertEqual(lent[0][1]["headword"], "casa")
            self.assertEqual(lent[0][1]["sentences"], glossreview.entry_sentences(self.where))
            self.assertIn("\u201ccasa\u201d", lent[0][3])


class Rebuilt(R.Entry):
    """THE SAME COMPUTER, ITS DICTIONARY REBUILT with the rows in another order: casa, row 1, is row 2, and row 1 is
    informatica.  A review and a kept translation stay with their word, and nothing of casa's is under informatica."""
    CASA = "Edificio destinato ad abitazione."

    def rebuild(self, casa=CASA, **kw):
        rebuilt(os.path.join(self.td, "dict"), casa, **kw)
        self.assertEqual(dictdoor.any_entry("it", self.eid)["headword"], "informatica")
        self.info = gloss_informatica(self.eid)
        if casa:
            self.now = dictdoor.search("it", "casa")["groups"][0]["entries"][0]["id"]
            self.assertNotEqual(self.now, self.eid)

    def by_row(self, folder):
        """The review's folder as a0.8.7 filed it: by the row, with neither the word nor the dictionary in it."""
        home = os.path.dirname(folder)
        with open(os.path.join(home, "state.json"), encoding="utf-8") as f:
            st = json.load(f)
        for k in ("source", "word"):
            st.pop(k, None)
        with open(os.path.join(home, "state.json"), "w", encoding="utf-8") as f:
            json.dump(st, f)
        old = os.path.join(glossreview.STORE, "entry-it-wiktionary-1-abc123")
        os.rename(home, old)
        return os.path.join(old, "folder")

    def nothing_under_informatica(self):
        st = glossreview.state("entry", self.where)
        self.assertEqual((st["folder"], st["asked"], st["waiting"], st["applied"]), (None, 0, 0, []))
        r = glossreview.prepare("entry", self.where, count=5)       # and nothing stands in its way
        with open(os.path.join(r["folder"], "chunks.jsonl"), encoding="utf-8") as f:
            self.assertEqual([json.loads(x)["fa"] for x in f], ["i calcolatori."])

    def taken_in_under_casa(self, folder):
        where = "it/en/" + self.now
        st = glossreview.state("entry", where)
        self.assertEqual((st["folder"], st["asked"], st["waiting"]), (folder, 1, 1))
        self.assertEqual([x["fa"] for x in glossreview.take("entry", where)["changed"]], ["destinato ad abitazione."])
        self.assertEqual(texts.sentence("it", "en", self.CASA)["chunks"][1]["en"], "meant to be lived in")
        self.assertEqual(texts.sentence("it", "en", INFO), self.info)
        self.assertEqual(glossreview.state("entry", self.where)["applied"], [])
        n, = [x["n"] for x in glossreview.state("entry", where)["applied"]]
        glossreview.take_back("entry", where, n)
        self.assertEqual(texts.sentence("it", "en", self.CASA)["chunks"][1]["en"], "for a dwelling")

    def test_answers_waiting_are_taken_in_for_their_word(self):
        folder = glossreview.prepare("entry", self.where, count=5)["folder"]
        Entry.answer(self, folder)
        self.rebuild()
        self.nothing_under_informatica()
        self.taken_in_under_casa(folder)

    def test_a_review_a087_filed_by_the_row(self):
        folder = self.by_row(glossreview.prepare("entry", self.where, count=5)["folder"])
        Entry.answer(self, folder)
        self.assertEqual(glossreview.state("entry", self.where)["folder"], folder, "not found before the rebuild")
        self.rebuild()
        self.nothing_under_informatica()
        self.taken_in_under_casa(folder)

    def test_a_review_of_an_entry_that_is_gone_is_in_nobody_s_way(self):
        folder = self.by_row(glossreview.prepare("entry", self.where, count=5)["folder"])
        Entry.answer(self, folder)
        self.rebuild(casa=None)
        self.nothing_under_informatica()
        self.assertTrue(os.path.isfile(os.path.join(folder, "answers.jsonl")), "the person's folder was removed")

    def test_another_line_of_the_entry_changed(self):
        folder = glossreview.prepare("entry", self.where, count=5)["folder"]
        Entry.answer(self, folder)
        self.rebuild(example="Vado a casa.")
        self.nothing_under_informatica()
        self.taken_in_under_casa(folder)

    def test_a_device_finds_its_job_by_the_content(self):
        def key(where):
            asked = []
            with mock.patch.object(syncjobs, "latest_asked", side_effect=lambda kind, also=None, **a: asked.append(a["key"])):
                DeviceDoor.ask(self, "state", {"count": 5}, surface="entry", where=where)
            self.assertEqual(len(set(asked)), 1, asked)
            return asked[0]
        was = key(self.where)
        self.assertEqual(DeviceDoor.ask(self, "prepare", {"send_to": "p"}, surface="entry", where=self.where)[1][0][1]["key"], was)
        self.rebuild()
        self.assertEqual(key("it/en/" + self.now), was)
        self.assertNotEqual(key(self.where), was, "casa's job on informatica's page")

    def test_a_job_asked_before_the_upgrade_is_not_lost_from_the_page(self):
        """a0.8.7 filed a device's job by the row, with no word in it: waiting while the device is upgraded and its
        dictionary rebuilt, it is still on casa's page, once, and never on informatica's."""
        def rec(n, do, at, **a):
            return {"id": n, "kind": "review", "state": "waiting", "at": at, "asked_at": at, "title": "",
                    "args": dict({"surface": "entry", "do": do, "code": "it", "gloss": "en"}, **a)}

        def shown(where):
            got, _l = DeviceDoor.ask(self, "state", {"count": 5}, surface="entry", where=where)
            return [(got[k] or {}).get("id") for k in ("prepare_job", "take_job")]
        ss = glossreview.entry_sentences(self.where)
        old = {"key": self.where, "where": self.where, "sentences": ss}
        asked = {"old": rec("old", "prepare", 10, **old),
                 "other": rec("other", "prepare", 20, **dict(old, sentences=["Altra frase."])),
                 "source": rec("source", "prepare", 30, **dict(old, where="it/en/it.altro:1"))}
        with mock.patch.object(syncjobs, "_doc", return_value={"asked": asked, "doing": {}}):
            self.assertEqual(shown(self.where), ["old", None])
            self.rebuild()
            now = "it/en/" + self.now
            self.assertEqual(shown(now), ["old", None])
            self.assertEqual(shown(self.where), [None, None], "casa's job on informatica's page")
            asked["took"] = rec("took", "take", 40, **old)
            asked["new"] = rec("new", "prepare", 50, headword="casa", sentences=ss, where=now,
                               key=glossreview.name_of("entry", now))
            self.assertEqual(shown(now), ["new", "took"], "the newest of each, once")
            self.assertEqual(shown(self.where), [None, None])

    # -- a translation kept from the entry's page (lib/dictdoor.py)
    def kept(self, eid):
        return {h: v["text"] for h, v in dictdoor.entry("it", eid, "en")["kept"]["translation"].items()}

    def keep(self):
        ss = dictdoor.entry("it", self.eid, "en")["sentences"]
        self.said = {x["hash"]: "T: " + x["text"] for x in ss}
        self.assertEqual(dictdoor.keep("it", self.eid, "en", "translation", {h: {"text": t} for h, t in self.said.items()}), 2)
        d = os.path.join(dictdoor.STORE, "it")
        name, = os.listdir(d)
        return d, name

    def test_a_kept_translation_is_found_after_the_rebuild(self):
        d, name = self.keep()
        self.rebuild()
        self.assertEqual(self.kept(self.eid), {})
        self.assertEqual(self.kept(self.now), self.said)
        self.assertEqual(os.listdir(d), [name])

    def test_a_translation_a087_kept_by_the_row(self):
        for before in (True, False):                    # its page opened once before the rebuild, or not
            shutil.rmtree(dictdoor.STORE, ignore_errors=True)
            if before is False:
                import dictdoor_harness
                dictdoor_harness.fixture(os.path.join(self.td, "dict"))
            d, name = self.keep()
            os.rename(os.path.join(d, name), os.path.join(d, "it.wiktionary-1.json"))
            if before:
                self.assertEqual(self.kept(self.eid), self.said)
            self.rebuild()
            self.assertEqual(self.kept(self.eid), {}, "casa's translation under informatica")
            self.assertEqual(self.kept(self.now), self.said)
            self.assertEqual(os.listdir(d), [name], "not moved to its own name")
            dictdoor.keep("it", self.eid, "en", "translation", {x["hash"]: {"text": "mine"} for x in
                                                                dictdoor.entry("it", self.eid, "en")["sentences"]})
            self.assertEqual(self.kept(self.now), self.said)
            self.assertEqual(list(self.kept(self.eid).values()), ["mine"])

    def test_a_kept_translation_of_the_lines_that_stayed(self):
        d, name = self.keep()
        self.rebuild(casa="Edificio per abitare.")
        self.assertEqual(list(self.kept(self.now).values()), ["T: Torno a casa."])
        self.assertEqual(len(os.listdir(d)), 2, "what was kept of the line that changed is lost")
        self.assertIn(name, os.listdir(d))
        self.assertEqual(self.kept(self.eid), {})


class DeviceDoor(R.Text):
    """serve.py's _review in the app: counted here, prepared and taken in there."""
    def ask(self, what, body=None, rows=(), where_=network.SELF, app=True, surface="text", where=None):
        said, lent = [], []
        h = mock.Mock(_where=lambda: where_, send_json=lambda d, code=200: said.append((d, code)),
                      _lend=lambda *a: lent.append(a))
        h._review_sent = lambda *a: serve.Handler._review_sent(h, *a)
        with mock.patch.object(serve.appmode, "on", return_value=app), \
                mock.patch.object(syncjobs, "who_can", return_value=list(rows)), \
                mock.patch.object(syncjobs, "switches", return_value={"send": True, "accept": False}):
            serve.Handler._review(h, surface, where or self.where, what, body or {})
        return said[0][0] if said else None, lent

    def test_the_state_counts_here_and_names_the_computers(self):
        got, _ = self.ask("state", {"count": 5}, [{"id": "p", "name": "Study", "can": True}])
        self.assertTrue(got["ok"] and got["device"], got)
        self.assertEqual((got["chunks"], got["sends"]), (1, [{"id": "p", "name": "Study"}]))
        self.assertNotIn("nobody", got)
        # what the one dialog reads: every count and word of the computer's own answer is in the device's too
        here, _ = self.ask("state", {"count": 5}, app=False)
        folder = {"folder", "request", "asked", "asked_part", "waiting"}
        self.assertEqual({k: v for k, v in here.items() if k not in folder}, {k: got.get(k) for k in here if k not in folder})
        got, _ = self.ask("state")
        self.assertEqual(got["nobody"]["why"], "pair")
        self.assertEqual([(l["id"], l["chunks"]) for l in got["levels"]], [("doubted", 1), ("odd", 1), ("all", 4)])

    def test_the_level_travels_and_an_older_computer_is_offered_the_first_alone(self):
        _g, lent = self.ask("prepare", {"send_to": "p", "share": 1, "level": "all"})
        self.assertEqual(lent[0][1]["level"], "all")
        got, lent = self.ask("prepare", {"send_to": "p", "level": "harsh"})
        self.assertFalse(got["ok"] or lent, "a level there is not")
        _g, lent = self.ask("prepare", {"send_to": "p"})
        self.assertEqual(lent[0][1]["level"], "doubted")
        # (the computer that prepares it, by the job's arguments)
        r = run(surface="text", do="prepare", unit="text:" + self.where, share=1, level="all")
        self.assertEqual((r["chunks"], r["level"]), (4, "all"))
        self.assertIn("level: everything", r["request"])

        def who(kind, args):
            return [{"id": "p", "name": "Study", "can": syncjobs._need_review({"reviews": True}, args)}]
        with mock.patch.object(syncjobs, "who_can", who), mock.patch.object(serve.appmode, "on", return_value=True), \
                mock.patch.object(syncjobs, "switches", return_value={"send": True, "accept": False}):
            said = []
            serve.Handler._review_sent(mock.Mock(send_json=lambda d, code=200: said.append(d)), "text", self.where, "state", {})
        self.assertEqual(said[0]["sends"], [{"id": "p", "name": "Study", "doubted": True}])

    def test_whose_glosses_a_text_s_are(self):
        self.assertEqual(glossreview.line_said("text", self.where)["own"], 4)
        rec = dict(texts.sentence("it", "en", "Il gatto dorme."), by="llm")
        with mock.patch.object(texts, "sentence", return_value=rec):
            self.assertEqual(glossreview.line_said("text", self.where)["own"], 0)

    def test_prepare_and_take_are_lent_and_nothing_is_made_here(self):
        for what in ("prepare", "take"):
            _g, lent = self.ask(what, {"send_to": "p", "count": 5})
            (kind, args, _why, title, unit, body), = lent
            self.assertEqual((kind, args["surface"], args["do"], unit), ("review", "text", what, "text:" + self.where))
            self.assertNotIn("where", args, "a path of this device's sent")
            self.assertTrue(title)
            self.assertEqual(body["send_to"], "p")
        self.assertFalse(os.path.exists(glossreview.folder_of("text", self.where)))
        for what in ("open", "back", "remove"):
            self.assertFalse(self.ask(what)[0]["ok"])

    def test_another_device_s_browser_prepares_it_on_this_computer(self):
        got, _ = self.ask("prepare", {"count": 5}, where_="lan", app=False)
        self.assertTrue(got["ok"], got)
        self.assertTrue(os.path.isdir(got["folder"]))
        got, _ = self.ask("state", {"count": 5}, where_="lan", app=False)
        self.assertTrue(got["on"], "the computer the folder is on is not named")
        # a device, the app or a browser let in here, never opens, undoes or removes, and never prepares over answers
        for what in ("open", "back", "remove"):
            got, _ = self.ask(what, {"n": 0}, where_="lan", app=False)
            self.assertFalse(got["ok"], what)
        d = glossreview.folder_of("text", self.where)
        line = json.loads(open(os.path.join(d, "chunks.jsonl"), encoding="utf-8").readline())
        R.answers(("text", self.where), [{"id": line["id"], "fa": "dorme.", "en": "sleeps", "class": "free"}])
        with self.assertRaisesRegex(syncjobs.JobFailed, "not taken in yet"):
            run(surface="text", do="prepare", unit="text:" + self.where, count=5, replace=True)
        got, _ = self.ask("prepare", {"count": 5, "replace": True}, where_="lan", app=False)
        self.assertIn("not taken in yet", got.get("error") or "", got)
        got, _ = self.ask("take", where_="lan", app=False)
        self.assertEqual([c["after"] for c in got["changed"]], [{"en": "sleeps"}])
        n = got["changed"][0]["n"]
        self.assertFalse(self.ask("back", {"n": n}, where_="lan", app=False)[0]["ok"])
        self.assertEqual(texts.sentence("it", "en", "Il gatto dorme.")["chunks"][1]["en"], "sleeps")
        self.assertTrue(self.ask("back", {"n": n}, app=False)[0]["ok"], "the computer's own page takes it back")


class Kind(unittest.TestCase):
    def test_a_device_takes_no_review(self):
        import appmode
        with mock.patch.object(appmode, "on", lambda: True):
            self.assertFalse(syncjobs.can_here("review", {})[0])
        self.assertFalse(syncjobs.KINDS["review"]["need"]({}, {}))
        need = syncjobs.KINDS["review"]["need"]
        self.assertTrue(need({"reviews": True}, {}))
        self.assertTrue(need({"reviews": True}, {"level": "doubted"}))
        self.assertFalse(need({"reviews": True}, {"level": "odd"}), "an older Parseh would prepare the doubtful alone")
        self.assertTrue(need({"reviews": syncjobs.REVIEW_V}, {"level": "all"}))
        self.assertFalse(need({"reviews": True}, {"surface": "entry"}), "an older Parseh takes its own row of that number")
        self.assertTrue(need({"reviews": syncjobs.REVIEW_V}, {"surface": "entry"}))


# the fixtures' own tests run in their module, not again here
for _c in (Text, Entry, Rebuilt, DeviceDoor):
    for _n in dir(_c):
        if _n.startswith("test_") and _n not in _c.__dict__:
            setattr(_c, _n, None)

if __name__ == "__main__":
    unittest.main()
