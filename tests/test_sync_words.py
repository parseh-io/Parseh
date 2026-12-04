# SPDX-License-Identifier: GPL-3.0-or-later
"""The Words door between devices (a0.8.0, lane F; docs/words.md "Sync" and "The pack on a device").

    python3 -m unittest tests.test_sync_words

  * the units: words/<pair>/schedule/<file>.json is a word's progress, pair.json a pair's
    settings, blocked.json the sentences flagged as bad -- found, located, hashed and titled
    as the learner knows them; anything else in a pair's folder is never a unit;
  * the rules, through the real exchange between two installs (tests/syncfake.py): a word
    studied on both keeps the newest answer, also against a version another device rested
    by a split; the blocked lists are combined and never asked about, not even a deletion;
    a pair's settings changed on both are asked;
  * the store hands an answer given elsewhere on a whole word to the part it belongs to,
    and a part split again keeps its history;
  * the practice pack built by a paired computer and fetched by a device that has no
    corpus, which then studies with it; a pack of another pair refused in words;
  * whether a pack is behind its corpus or dictionary (wordpack_stale), and pictures for
    Words only (the ids of the packs' pictograms, the Settings job they start).
"""
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
from datetime import timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from synctree import SyncTree                  # noqa: E402
from syncfake import World                     # noqa: E402
from test_sync_jobs import Jobs                # noqa: E402
import test_wordstore as TW                    # noqa: E402
import words_fixture as F                      # noqa: E402
import corpus                                  # noqa: E402
import lookup                                  # noqa: E402
import syncexchange as X                       # noqa: E402
import synclog                                 # noqa: E402
import syncjobs as J                           # noqa: E402
import syncrules as R                          # noqa: E402
import syncunits                               # noqa: E402
import wordjobs                                # noqa: E402
import wordpack                                # noqa: E402
import wordstore                               # noqa: E402

FA = wordstore.file_of("سگ")[:-5]           # a Persian key, percent-encoded
JA = wordstore.file_of("日本")[:-5]


def read(path):
    with open(path, "rb") as fh:
        return fh.read()


def sched(at, rating="good", reps=1, **extra):
    doc = {"head": "cane", "trans": "", "level": 1, "rank": 10,
           "state": {"state": "review", "reps": reps, "last_review": at, "due": at, "interval": 3},
           "history": [{"at": at, "rating": rating, "result": "right", "trans": "dog"}]}
    doc.update(extra)
    return json.dumps(doc, ensure_ascii=False)


# ------------------------------------------------------------------ the units
class Units(SyncTree):
    def setUp(self):
        super().setUp()
        self.w("words/it-en/pair.json", '{"settings": {"new_per_day": 10}}')
        self.w("words/it-en/blocked.json", '{"refs": {"tatoeba:1-2": {"at": "2026-12-01T10:00:00+00:00"}}}')
        self.w("words/it-en/schedule/cane.json", sched("2026-12-01T10:00:00+00:00"))
        self.w("words/it-en/schedule/cane%7Cdog.json", sched("2026-12-01T10:00:00+00:00"))
        self.w("words/fa-en/schedule/%s.json" % FA, sched("2026-12-01T10:00:00+00:00"))
        self.w("words/ar.egy-en/schedule/%s.json" % JA, sched("2026-12-01T10:00:00+00:00"))
        # never units: a cache, a temporary file, a name wordstore never makes, a folder that is no pair
        self.w("words/it-en/cache.json", "{}")
        self.w("words/it-en/schedule/.cane.json.ab12.tmp", "{}")
        self.w("words/it-en/schedule/bad%ZZ.json", "{}")
        self.w("words/it-en/schedule/notes.txt", "x")
        self.w("words/Not A Pair/pair.json", "{}")
        self.w("words/README.md", "x")

    def test_every_unit_found_by_its_id_and_nothing_else(self):
        self.assertEqual([i for i in self.ids() if i.startswith("word")], sorted([
            "wordblock:it-en", "wordpair:it-en", "wordprog:it-en/cane", "wordprog:it-en/cane%7Cdog",
            "wordprog:fa-en/" + FA, "wordprog:ar.egy-en/" + JA]))

    def test_rules_files_and_locate(self):
        self.assertEqual(syncunits.rule_of("wordprog:it-en/cane"), syncunits.PROGRESS)
        self.assertEqual(syncunits.rule_of("wordpair:it-en"), syncunits.CHOICE)
        self.assertEqual(syncunits.rule_of("wordblock:it-en"), syncunits.ADDITIONS)
        by = {u.id: u for u in syncunits.walk()}
        self.assertEqual(syncunits.files_of(by["wordprog:it-en/cane%7Cdog"]),
                         {"schedule/cane%7Cdog.json": self.p("words/it-en/schedule/cane%7Cdog.json")})
        self.assertEqual(list(syncunits.files_of(by["wordpair:it-en"])), ["pair.json"])
        self.assertEqual(list(syncunits.files_of(by["wordblock:it-en"])), ["blocked.json"])
        for u in by.values():
            got = syncunits.locate(u.id)
            self.assertEqual((got.where, got.key, got.rule), (u.where, u.key, u.rule), u.id)
        # a unit a partner sends that is not here yet is located where wordstore will read it
        got = syncunits.locate("wordprog:de-en/hund")
        self.assertEqual(syncunits.path_of(got, "schedule/hund.json"), self.p("words/de-en/schedule/hund.json"))
        for bad in ("wordprog:../x/y", "wordprog:it-en/..", "wordprog:it-en/a/b", "wordprog:it-en/bad%ZZ",
                    "wordprog:it-en/.cane", "wordpair:it-en/x", "wordblock:Not A Pair", "wordpair:", "wordprog:it-en"):
            with self.assertRaises(KeyError, msg=bad):
                syncunits.locate(bad)

    def test_a_touched_path_finds_its_unit(self):
        f = lambda p: sorted(u.id for u in syncunits.units_for(self.p(p)))   # noqa: E731
        self.assertEqual(f("words/it-en/schedule/cane.json"), ["wordprog:it-en/cane"])
        self.assertEqual(f("words/it-en/blocked.json"), ["wordblock:it-en"])
        self.assertEqual(f("words/it-en/cache.json"), [])
        self.assertEqual(f("words/it-en"), ["wordblock:it-en", "wordpair:it-en", "wordprog:it-en/cane",
                                            "wordprog:it-en/cane%7Cdog"])

    def test_a_schedule_wordstore_writes_is_a_unit(self):
        wordstore._write_json(os.path.join(self.p("words/tr-en/schedule"), wordstore.file_of("ılık|warm")), {})
        self.assertIn("wordprog:tr-en/" + wordstore.file_of("ılık|warm")[:-5], self.ids())

    def test_titles_say_the_word_never_the_file(self):
        self.assertEqual(R.title("wordprog:it-en/cane%7Cdog"), "Words, Italian–English: cane (dog)")
        self.assertEqual(R.title("wordprog:fa-en/" + FA), "Words, Persian–English: سگ")
        self.assertEqual(R.title("wordprog:ar.egy-en/" + JA), "Words, Egyptian Arabic–English: 日本")
        self.assertEqual(R.title("wordpair:it-en"), "Words, Italian–English: the settings")
        self.assertEqual(R.title("wordblock:it-en"), "Words, Italian–English: the sentences flagged as bad")


# ------------------------------------------------------------------ the rules, between two installs
class Rules(unittest.TestCase):
    def setUp(self):
        self.w = World("A", "B").__enter__()
        self.A, self.B = self.w.A, self.w.B
        self._rules = dict(X.RULES)
        self._hooks = (list(X.ON_TAKEN), list(X.BEFORE_PULL), list(X.AFTER_PULL))
        R.install()

    def tearDown(self):
        X.RULES.clear()
        X.RULES.update(self._rules)
        X.ON_TAKEN[:], X.BEFORE_PULL[:], X.AFTER_PULL[:] = self._hooks
        R.close()
        self.w.__exit__(None, None, None)

    def both(self):
        with self.w.on(self.A):
            got = X.sync_with(self.B.id)
        with self.w.on(self.B):
            X.sync_with(self.A.id)
        return got

    def units(self, inst):
        with self.w.on(inst):
            synclog.scan()
            return {r["unit"]: r["hash"] for r in synclog.rows("word", deleted=False)}

    def quiet(self):
        for inst in (self.A, self.B):
            with self.w.on(inst):
                self.assertFalse(hasattr(R, "questions"))
                self.assertEqual(X.pending(), [], inst.name)
        self.assertEqual(self.units(self.A), self.units(self.B))

    S = "words/it-en/schedule/"

    def test_the_newest_answer_wins_and_different_words_combine(self):
        A, B = self.A, self.B
        A.w(self.S + "cane.json", sched("2026-12-01T10:00:00+00:00"))
        self.both()
        A.w(self.S + "cane.json", sched("2026-12-02T10:00:00+00:00", "good", reps=2))
        B.w(self.S + "cane.json", sched("2026-12-02T11:00:00+01:00", "again", reps=2))   # 10:00 UTC: the same time...
        B.w(self.S + "cane.json", sched("2026-12-02T12:00:00+01:00", "again", reps=2))   # ...then an hour later
        B.w(self.S + "gatto.json", sched("2026-12-02T09:00:00+00:00", "easy"))
        A.w("words/fa-en/schedule/%s.json" % FA, sched("2026-12-02T09:00:00+00:00", "hard"))
        got = self.both()
        self.assertEqual(got["held"], [], got)
        for inst in (A, B):
            self.assertIn(b'"again"', inst.read(self.S + "cane.json"), inst.name)
            self.assertIn(b'"easy"', inst.read(self.S + "gatto.json"), inst.name)
            self.assertIn(b'"hard"', inst.read("words/fa-en/schedule/%s.json" % FA), inst.name)
        self.quiet()

    def test_a_word_answered_elsewhere_beats_its_rest_and_a_later_rest_beats_no_answer(self):
        A, B = self.A, self.B
        A.w(self.S + "banca.json", sched("2026-12-01T10:00:00+00:00"))
        self.both()
        # A's pack split the word and rested it; B, whose pack did not, answered the whole word later
        A.w(self.S + "banca.json", sched("2026-12-01T10:00:00+00:00", retired="split",
                                         retired_at="2026-12-02T08:00:00+00:00"))
        B.w(self.S + "banca.json", sched("2026-12-02T09:00:00+00:00", "again", reps=2))
        self.assertEqual(self.both()["held"], [])
        for inst in (A, B):
            doc = json.loads(inst.read(self.S + "banca.json"))
            self.assertNotIn("retired", doc, inst.name)
            self.assertEqual(doc["history"][-1]["rating"], "again", inst.name)
        self.quiet()
        # with no answer between them, the newer rest wins over a bring-forward made before it
        A.w(self.S + "banca.json", sched("2026-12-02T09:00:00+00:00", "again", reps=2, retired="split",
                                         retired_at="2026-12-03T08:00:00+00:00"))
        B.w(self.S + "banca.json", sched("2026-12-02T09:00:00+00:00", "again", reps=2,
                                         brought="2026-12-03T07:00:00+00:00"))
        self.assertEqual(self.both()["held"], [])
        for inst in (A, B):
            self.assertEqual(json.loads(inst.read(self.S + "banca.json")).get("retired"), "split", inst.name)
        self.quiet()

    def test_keeping_a_word_on_form_1_travels_and_the_newer_choice_wins(self):
        # a0.8.0 review, point 5: the choice is in the schedule file (progress), its `at` a change of its own
        A, B = self.A, self.B
        A.w(self.S + "banca.json", sched("2026-12-01T10:00:00+00:00"))
        self.both()
        A.w(self.S + "banca.json", sched("2026-12-01T10:00:00+00:00",
                                         form1={"on": True, "at": "2026-12-03T08:00:00+00:00"}))
        self.assertEqual(self.both()["held"], [])
        self.assertTrue(json.loads(B.read(self.S + "banca.json"))["form1"]["on"])
        self.quiet()
        # with no answer between them, the newer choice wins, whichever side it is on
        # (several times over: two versions alike in every other mark are told apart by their hashes,
        # which would pick one side or the other by chance)
        for hour, (newer, older) in enumerate(((A, B), (B, A)) * 3):
            on = newer is A
            newer.w(self.S + "banca.json", sched("2026-12-01T10:00:00+00:00",
                                                 form1={"on": on, "at": "2026-12-03T%02d:30:00+00:00" % (hour + 10)}))
            older.w(self.S + "banca.json", sched("2026-12-01T10:00:00+00:00",
                                                 form1={"on": not on, "at": "2026-12-03T%02d:00:00+00:00" % (hour + 10)}))
            self.assertEqual(self.both()["held"], [])
            for inst in (A, B):
                self.assertIs(json.loads(inst.read(self.S + "banca.json"))["form1"]["on"], on, inst.name)
            self.quiet()
        self.quiet()

    def test_the_blocked_lists_are_combined_and_never_asked(self):
        A, B = self.A, self.B
        P = "words/it-en/blocked.json"
        A.w(P, json.dumps({"refs": {"tatoeba:1-2": {"at": "2026-12-01T10:00:00+00:00", "src": "uno"}}}))
        self.both()
        A.w(P, json.dumps({"refs": {"tatoeba:1-2": {"at": "2026-12-01T10:00:00+00:00", "src": "uno"},
                                    "tatoeba:3-4": {"at": "2026-12-02T10:00:00+00:00", "src": "tre"}}}))
        B.w(P, json.dumps({"refs": {"tatoeba:1-2": {"at": "2026-12-01T10:00:00+00:00", "src": "uno"},
                                    "pivot:5-6-7": {"at": "2026-12-02T11:00:00+00:00", "src": "cinque"}}}))
        self.assertEqual(self.both()["held"], [])
        for inst in (A, B):
            self.assertEqual(sorted(json.loads(inst.read(P))["refs"]), ["pivot:5-6-7", "tatoeba:1-2", "tatoeba:3-4"],
                             inst.name)
        self.quiet()
        # deleted on one side while flagged on the other: no question, the list stays
        os.unlink(A.p(P))
        refs = json.loads(B.read(P))["refs"]
        refs["text:abcdef012345"] = {"at": "2026-12-03T10:00:00+00:00", "src": "sei"}
        B.w(P, json.dumps({"refs": refs}))
        self.assertEqual(self.both()["held"], [])
        for inst in (A, B):
            self.assertIn("text:abcdef012345", json.loads(inst.read(P))["refs"], inst.name)
        self.quiet()

    def test_a_pairs_settings_changed_on_both_the_newer_wins(self):
        A, B = self.A, self.B
        P = "words/it-en/pair.json"
        A.w(P, json.dumps({"settings": {}}))
        self.both()
        A.w(P, json.dumps({"settings": {"new_per_day": 5}}))
        self.units(A)
        time.sleep(0.05)
        B.w(P, json.dumps({"settings": {"new_per_day": 40}}))       # the newer
        self.units(B)
        with self.w.on(A):
            got = X.sync_with(B.id)
            self.assertEqual(got["held"], [])
            line = [e for e in R.settled() if e["unit"] == "wordpair:it-en"]
            self.assertEqual([(e["what"], e["here_won"]) for e in line], [("newer", False)])
            self.assertEqual(R.title("wordpair:it-en"), "Words, Italian–English: the settings")
        self.both()
        for inst in (A, B):
            self.assertEqual(json.loads(inst.read(P))["settings"], {"new_per_day": 40}, inst.name)
        self.quiet()


# ------------------------------------------------------------------ the store, after sync brought another device's file
class Store(TW.Base):
    def setUp(self):
        super().setUp()
        # banca without its unsorted sentence: once split, the whole word has nothing left and rests
        self.rebuild(lambda c: c.execute("DELETE FROM sent WHERE key = 'banca' AND trans = ''"))

    def reconcile(self, now):
        c = wordstore._open_pack(*self.pair)
        try:
            return wordstore._reconcile(wordstore.pair_dir(*self.pair), c, "banca", now)
        finally:
            c.close()

    def test_an_answer_on_the_whole_word_from_elsewhere_reaches_its_part(self):
        wordstore.answer(*self.pair, "banca", {"form": 1, "result": "right", "trans": "bank"}, TW.T0)
        self.assertEqual(self.sched("banca")["retired"], "split")
        bank, bench = self.sched("banca|bank")["state"], self.sched("banca|bench")["state"]
        # another device, whose pack does not split banca, answered it on a "bench" sentence; sync brought it back to life
        later = TW.T0 + timedelta(days=2)
        theirs = dict(self.sched("banca"))
        for k in ("retired", "retired_at"):
            theirs.pop(k)
        theirs["state"] = dict(theirs["state"], reps=7, lapses=1, last_review=later.isoformat())
        theirs["history"] = theirs["history"] + [{"at": later.isoformat(), "rating": "again", "result": "wrong",
                                                  "trans": "bench", "form": 2}]
        with open(os.path.join(self.sdir(), "banca.json"), "w", encoding="utf-8") as fh:
            json.dump(theirs, fh)
        self.assertTrue(self.reconcile(later + timedelta(minutes=1)))
        self.assertEqual(self.sched("banca")["retired"], "split")
        self.assertEqual(self.sched("banca|bench")["state"], theirs["state"])
        self.assertEqual(self.sched("banca|bank")["state"], bank)
        self.assertNotEqual(bench, theirs["state"])

    def test_a_part_split_again_keeps_its_history(self):
        wordstore.answer(*self.pair, "banca", {"form": 1, "result": "right", "trans": "bank"}, TW.T0)
        later = TW.T0 + timedelta(days=4)
        wordstore.answer(*self.pair, "banca|bench", {"form": 2, "result": "wrong", "trans": "bench"}, later)
        self.rebuild(lambda c: c.execute("UPDATE trans SET split = 0 WHERE key = 'banca'"))
        self.reconcile(later + timedelta(minutes=1))
        self.assertEqual(self.sched("banca|bench")["retired"], "merged")
        self.rebuild(lambda c: c.execute("UPDATE trans SET split = 1 WHERE key = 'banca'"))
        self.reconcile(later + timedelta(minutes=2))
        s = self.sched("banca|bench")
        self.assertNotIn("retired", s)
        self.assertEqual([h["rating"] for h in s["history"]], ["again"])


# ------------------------------------------------------------------ is a pack behind?
class Stale(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="wordjobs-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for mod, name, value in ((wordpack, "CORPUS_DIR", os.path.join(self.tmp, "corpus")),
                                 (corpus, "CORPUS_DIR", os.path.join(self.tmp, "corpus")),
                                 (lookup, "DICT_DIR", os.path.join(self.tmp, "dict"))):
            old = getattr(mod, name)
            setattr(mod, name, value)
            self.addCleanup(setattr, mod, name, old)

    def corpus(self, built):
        c = corpus.create(corpus.path_for("it", "en"))
        c.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('built', ?)", (built,))
        c.commit()
        c.close()

    def pack(self, **meta):
        c = F.italian(wordpack.path_for("it", "en"))
        for k, v in meta.items():
            c.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (k, v))
        c.commit()
        c.close()
        st = os.stat(wordpack.path_for("it", "en"))
        os.utime(wordpack.path_for("it", "en"), (st.st_atime + 60, st.st_mtime + 60))

    def test_missing_current_and_behind(self):
        self.assertEqual(wordjobs.pack_state("it", "en")["state"], "missing")
        self.assertEqual(wordjobs.wordpack_stale("it", "en"), "")
        self.corpus("2026-12-01")
        self.pack(corpus_built="2026-12-01", built="2026-12-01")
        st = wordjobs.pack_state("it", "en")
        self.assertEqual((st["state"], st["why"], st["corpus"]), ("current", "", True))
        self.assertGreater(st["words"], 0)
        # the corpus fetched again (another day's stamp)
        self.corpus("2026-12-05")
        self.assertIn("corpus", wordjobs.wordpack_stale("it", "en"))
        # the same day's stamp, but the file is newer than the pack
        self.pack(corpus_built="2026-12-05")
        self.assertEqual(wordjobs.wordpack_stale("it", "en"), "")
        st = os.stat(corpus.path_for("it", "en"))
        os.utime(corpus.path_for("it", "en"), (st.st_atime + 3600, st.st_mtime + 3600))
        self.assertIn("corpus", wordjobs.wordpack_stale("it", "en"))

    def test_a_dictionary_installed_after_the_pack(self):
        self.pack(dict_built="")
        self.assertEqual(wordjobs.wordpack_stale("it", "en"), "")
        os.makedirs(lookup.DICT_DIR)
        c = sqlite3.connect(lookup.path_for("it"))
        c.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
        c.execute("INSERT INTO meta VALUES ('built', '2026-12-04')")
        c.commit()
        c.close()
        self.assertIn("dictionary", wordjobs.wordpack_stale("it", "en"))

    def test_a_fetched_pack_on_a_device_with_sentences_is_judged_by_them(self):
        # lane K: it was "never behind"; a device that has sentences of its own builds the pack here when
        # they are newer than those the computer built it from -- only NEWER, as dates: two devices fetch
        # on different days, so a stamp that merely differs says nothing
        self.corpus("2026-12-05")
        self.pack(corpus_built="2026-12-07", fetched_from="the office")
        st = wordjobs.pack_state("it", "en")
        self.assertEqual((st["state"], st["action"], st["fetched_from"]), ("current", "", "the office"))
        self.pack(corpus_built="2026-11-01", fetched_from="the office")
        st = wordjobs.pack_state("it", "en")
        self.assertEqual((st["state"], st["action"]), ("behind", "build"))
        self.assertIn("sentences here are newer", st["why"])
        self.assertIn("newer", wordjobs.wordpack_stale("it", "en"))
        self.pack(format="0")
        self.assertEqual(wordjobs.pack_state("it", "en")["state"], "old format")
        self.assertTrue(wordjobs.wordpack_stale("it", "en"))

    def test_a_fetched_pack_with_no_sentences_here_is_judged_by_what_its_computer_last_said(self):
        old = (J.ASK_IN_BACKGROUND, dict(J._CAPS))
        self.addCleanup(lambda: (setattr(J, "ASK_IN_BACKGROUND", old[0]), J._CAPS.clear(), J._CAPS.update(old[1])))
        J.ASK_IN_BACKGROUND = False
        J._CAPS.pop("pc-office", None)
        self.pack(corpus_built="2026-12-01", dict_built="2026-11-20", fetched_from="the office",
                  fetched_from_id="pc-office", made_at="1000.0")
        st = wordjobs.pack_state("it", "en")
        self.assertEqual((st["state"], st["fetched_from_id"], st["corpus"]), ("current", "pc-office", False),
                         "never heard from: nothing to call it behind by")

        def said(**row):
            row.setdefault("corpus_built", "2026-12-01")
            row.setdefault("dict_built", "2026-11-20")
            J._CAPS["pc-office"] = {"caps": {"word_packs": {"it-en": row}}, "at": time.time(), "name": "the office"}
            return wordjobs.pack_state("it", "en")
        st = said(pack={"state": "current", "size": 1, "made_at": 1000.0})
        self.assertEqual(st["state"], "current")
        st = said(corpus_built="2026-12-08")
        self.assertEqual((st["state"], st["action"]), ("behind", "fetch"))
        self.assertIn("the office has fetched its sentences again", st["why"])
        self.assertIn("dictionary", said(dict_built="2026-12-08")["why"])
        st = said(pack={"state": "behind", "size": 1, "made_at": 1000.0})
        self.assertEqual((st["state"], st["action"]), ("behind", "fetch"))
        st = said(pack={"state": "current", "size": 1, "made_at": 5000.0})
        self.assertEqual((st["state"], st["action"], st["why"]), ("behind", "fetch",
                                                                  "the office has built the pack again since"))

    def test_a_packs_size_before_it_is_built(self):
        self.assertEqual(wordjobs.estimate_size("it", "en"), 29_000_000)
        self.assertEqual(wordjobs.estimate_size("de", "en"), None)
        self.assertEqual(wordjobs.estimate_size("it", "en", 721_766 * 2), 58_000_000)
        self.assertEqual(wordjobs.estimate_size("de", "en", 400_000), int(29_000_000 / 721_766 * 400_000))
        self.assertEqual(wordjobs.estimate_size("zh", "en", 100_000), int(48_000_000 / 280_448 * 100_000))
        self.assertEqual(wordjobs.estimate_size("ca", "en", 900), wordjobs.PACK_FLOOR)

    def test_install_checks_then_swaps_whole(self):
        src = os.path.join(self.tmp, "in.db")
        F.italian(src).close()
        self.pack(built="old")
        before = read(wordpack.path_for("it", "en"))
        with self.assertRaises(wordjobs.WordsJobError):
            wordjobs.install(src, "fa", "en")                         # the pack of another pair
        bad = os.path.join(self.tmp, "bad.db")
        with open(bad, "wb") as fh:
            fh.write(b"not a pack at all" * 100)
        with self.assertRaises(wordjobs.WordsJobError):
            wordjobs.install(bad, "it", "en")
        self.assertEqual(read(wordpack.path_for("it", "en")), before)
        self.assertEqual([n for n in os.listdir(wordpack.CORPUS_DIR) if n.startswith(".")], [])
        path = wordjobs.install(src, "it", "en", built_on="the office")
        st = wordjobs.pack_state("it", "en")
        self.assertEqual((path, st["state"], st["fetched_from"]), (wordpack.path_for("it", "en"), "current",
                                                                  "the office"))
        with self.assertRaises(wordjobs.WordsJobError):
            wordjobs.pack_state("xx", "en")

    def test_pictograms_of_the_packs(self):
        self.pack()
        ids = wordjobs.pack_pictogram_ids("it", "en")
        self.assertIn(2317, ids)
        F.persian(wordpack.path_for("fa", "en")).close()
        both = wordjobs.words_pictogram_ids()
        self.assertTrue(set(ids) <= set(both))
        self.assertEqual(both, sorted(set(both)))

    def test_pictures_for_words_only_start_the_settings_job(self):
        import getarasaac
        seen = {}

        def fake_start(locales, resolution=300, update=False, ids=None, refresh=False):
            seen.update(locales=locales, ids=ids, refresh=refresh)
            return {"ok": True}, 200
        old = getarasaac.start
        getarasaac.start = fake_start
        self.addCleanup(setattr, getarasaac, "start", old)
        old_dir = getarasaac.ARASAAC_DIR
        getarasaac.ARASAAC_DIR = os.path.join(self.tmp, "arasaac")
        self.addCleanup(setattr, getarasaac, "ARASAAC_DIR", old_dir)
        got, status = wordjobs.start_pictures()
        self.assertEqual((status, got.get("code")), (400, "no-pack"))
        self.pack()
        self.assertEqual(wordjobs.start_pictures(update=True), ({"ok": True}, 200))
        self.assertEqual(seen["ids"], wordjobs.pack_pictogram_ids("it", "en"))
        self.assertEqual((seen["refresh"], seen["locales"][0]), (True, "en"))
        self.assertIn("it", seen["locales"])
        plan = wordjobs.pictures_plan()
        self.assertEqual(plan["ids"], len(seen["ids"]))
        self.assertGreater(plan["plan"]["download"], 0)

    def test_getarasaac_start_hands_refresh_to_get_pictures(self):
        import getarasaac
        got = {}
        done = threading.Event()

        def fake_get(ids, locales=("en",), resolution=None, *, refresh=False, say=print, progress=None, cancel=None):
            got.update(ids=ids, refresh=refresh)
            done.set()
            return len(ids)
        old = (getarasaac.get_pictures, getarasaac.ARASAAC_DIR)
        getarasaac.get_pictures = fake_get
        getarasaac.ARASAAC_DIR = os.path.join(self.tmp, "arasaac")
        os.makedirs(getarasaac.ARASAAC_DIR)

        def back():
            getarasaac.get_pictures, getarasaac.ARASAAC_DIR = old
        self.addCleanup(back)
        answer, status = getarasaac.start(["en"], 300, ids=[2318, 2317], refresh=True)
        self.assertEqual(status, 200, answer)
        self.assertTrue(done.wait(10))
        for _ in range(100):
            if not getarasaac.running():
                break
            time.sleep(0.05)
        self.assertEqual(got, {"ids": [2317, 2318], "refresh": True})


# ------------------------------------------------------------------ the pack as a job
def fake_build(code, gloss, say=print, progress=None, cancel=None):
    """wordpack.build as the job calls it: the fixture's pack, stamped with the corpus it was made from."""
    fake_build.calls.append((code, gloss))
    if progress:
        progress(1, 2, "build")
    c = F.italian(wordpack.path_for(code, gloss))
    c.execute("INSERT OR REPLACE INTO meta VALUES ('corpus_built', ?)",
              ((corpus.about(code, gloss) or {}).get("built", ""),))
    c.execute("INSERT OR REPLACE INTO meta VALUES ('built', '2026-12-03')")
    c.commit()
    c.close()
    return wordpack.path_for(code, gloss)


class PackJob(Jobs):
    def setUp(self):
        super().setUp()
        self.switch(self.B, send=True)
        self.switch(self.A, accept=True)
        fake_build.calls = []
        self._build = getattr(wordpack, "build", None)      # (lane C's builder; this test never runs it)
        wordpack.build = fake_build
        with self.on(self.A):                            # the computer: the Italian corpus, no pack yet
            c = corpus.create(corpus.path_for("it", "en"))
            c.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('built', '2026-12-01')")
            c.commit()
            c.close()

    def tearDown(self):
        if self._build is None:
            del wordpack.build
        else:
            wordpack.build = self._build
        super().tearDown()

    def fetch(self, code="it", gloss="en"):
        with self.on(self.B):
            self.assertFalse(J.can_here("words-pack", {"lang": code, "gloss": gloss})[0])
            jid = J.start_words_pack(code, gloss)["id"]
        self.step(self.B, 4)
        return jid

    def test_who_can_build_which_pack(self):
        with self.on(self.B):
            self.assertEqual([(p["id"], p["can"]) for p in J.who_can("words-pack", {"lang": "it", "gloss": "en"})],
                             [(self.A.id, True)])
            self.assertEqual([p["can"] for p in J.who_can("words-pack", {"lang": "ja", "gloss": "en"})], [False])
            ok, why = J.can_here("words-pack", {"lang": "it", "gloss": "en"})
            self.assertIn("Italian–English sentences", why)

    def test_a_device_with_no_corpus_gets_the_pack_and_studies_with_it(self):
        jid = self.fetch()
        st = self.state(self.B, jid)
        self.assertEqual(st["state"], "done", st)
        self.assertEqual(fake_build.calls, [("it", "en")])
        with self.on(self.B):
            self.assertFalse(os.path.exists(corpus.path_for("it", "en")), "the device holds no corpus")
            ps = wordjobs.pack_state("it", "en")
            self.assertEqual((ps["state"], ps["fetched_from"], ps["corpus"]), ("current", "A", False))
            self.assertEqual(J.words_pack_job("it", "en")["id"], jid)
            self.assertEqual(J.news()[0]["title"], "Practice pack ready")
            got = wordstore.next("it", "en", {}, TW.T0)
            self.assertEqual(got["state"], "ok", got)
            self.assertIn(":::exercise", got["exercise"]["markdown"])
        self.assertEqual([n for n in os.listdir(self.B.p("corpus")) if n.startswith(".")], [])

    def test_the_notification_lands_on_the_pairs_page(self):
        # lane K: it was "/m/words/", which nothing serves
        import wordspage
        self.fetch()
        with self.on(self.B):
            self.assertEqual(J.news()[0]["link"], "/words/it-en/")
            self.assertEqual(J.news()[0]["link"], wordspage.pair_url("it", "en"))

    def test_a_fetched_pack_is_behind_once_its_computer_fetched_its_sentences_again(self):
        J.ASK_IN_BACKGROUND = False
        self.addCleanup(setattr, J, "ASK_IN_BACKGROUND", True)
        self.fetch()
        with self.on(self.B):
            J.who_can("words-pack", {"lang": "it", "gloss": "en"})     # what the sheet asks: A's answer heard
            ps = wordjobs.pack_state("it", "en")
            self.assertEqual((ps["state"], ps["fetched_from_id"]), ("current", self.A.id), ps)
        with self.on(self.A):                            # the computer fetches its Italian sentences again
            c = corpus.create(corpus.path_for("it", "en"))
            c.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('built', '2026-12-09')")
            c.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('pairs', '400000')")
            c.commit()
            c.close()
            J._HERE.clear()
            row = J.capabilities()["word_packs"]["it-en"]
            self.assertEqual((row["corpus_built"], row["pairs"], row["pack"]["state"]), ("2026-12-09", "400000",
                                                                                        "behind"))
        with self.on(self.B):
            J._CAPS.clear()
            got = {p["id"]: p for p in __import__("wordspage").pack_from("it", "en")}
            ps = wordjobs.pack_state("it", "en")
            self.assertEqual((ps["state"], ps["action"]), ("behind", "fetch"), ps)
            self.assertIn("A has fetched its sentences again", ps["why"])
            # the sheet's size: A's own pack is behind, so not "theirs": estimated from A's 400,000 pairs
            self.assertEqual((got[self.A.id]["size"], got[self.A.id]["size_how"]),
                             (wordjobs.estimate_size("it", "en", 400000), "estimate"))
            # fetched again: current
            J.start_words_pack("it", "en", prefer=self.A.id)
        self.step(self.B, 4)
        with self.on(self.B):
            J._CAPS.clear()
            J.who_can("words-pack", {"lang": "it", "gloss": "en"})
            self.assertEqual(wordjobs.pack_state("it", "en")["state"], "current", "fetched again: current at once")
            got = {p["id"]: p for p in __import__("wordspage").pack_from("it", "en")}
            self.assertEqual(got[self.A.id]["size_how"], "theirs")
            self.assertEqual(got[self.A.id]["size"], os.path.getsize(wordpack.path_for("it", "en")))

    def test_a_current_pack_is_sent_as_it_is_and_one_open_job_per_pair(self):
        self.fetch()
        with self.on(self.B):
            first = J.start_words_pack("it", "en")
            self.assertEqual(J.start_words_pack("it", "en")["id"], first["id"], "asked once while it is open")
        self.step(self.B, 4)
        self.assertEqual(self.state(self.B, first["id"])["state"], "done")
        self.assertEqual(fake_build.calls, [("it", "en")], "A's own pack was current: not built again")

    def test_a_pack_of_another_pair_is_refused_in_words(self):
        def wrong(rec, say):
            path = os.path.join(J._files_dir(rec["id"]), "out", "pack.words.db")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            F.persian(path).close()
            return {"result": {"built_on": "A"}, "outputs": {"pack.words.db": path}}
        J.RUNNERS["words-pack"] = wrong
        jid = self.fetch()
        st = self.state(self.B, jid)
        self.assertEqual(st["state"], "failed", st)
        self.assertIn("another pair", st["reason"])
        with self.on(self.B):
            self.assertFalse(os.path.exists(wordpack.path_for("it", "en")))


if __name__ == "__main__":
    unittest.main()
