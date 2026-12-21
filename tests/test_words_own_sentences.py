# SPDX-License-Identifier: GPL-3.0-or-later
"""Your own sentences in the Words door (a0.8.5, the seven points: 6; lib/wordsentences.py; docs/words.md "Your own
sentences").

    python3 -m unittest tests.test_words_own_sentences

The learner adds a sentence of his own to a pair, ties each word he wants it to count for to its word(s) in the
translation and chooses its meaning.  They are kept apart from the pack (words/<pair>/sentences/<id>.json): a pack
rebuilt with other rules leaves every sentence and its links as they were, a link that no longer finds its word or
its meaning is kept and said "needs a look", and they are drawn before every other kind, still at random.  Every test
runs in its own root with tests/words_fixture.py's Italian pack and passes `now` everywhere.  The sync side is
tests/test_sync_words_sentences.py."""
import collections
import json
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import words_fixture as F                                      # noqa: E402
import wordgen                                                 # noqa: E402
import wordpack                                                # noqa: E402
import wordstore                                               # noqa: E402
import wordsentences as WS                                     # noqa: E402

TZ = timezone(timedelta(hours=1))
T0 = datetime(2026, 12, 21, 10, 0, tzinfo=TZ)
P = ("it", "en")

SRC = "Il cane dorme sulla banca del parco."
DST = "The dog sleeps on the park bench."


def no_clock():
    raise AssertionError("the store read the clock")


def span(text, word, nth=0):
    at = -1
    for _ in range(nth + 1):
        at = text.find(word, at + 1)
    assert at >= 0, (text, word)
    return [at, len(word)]


def link(word, meaning, ties, src=SRC, dst=DST, key=None, own=None):
    at, n = span(src, word)
    out = {"at": at, "len": n, "meaning": meaning, "ties": [span(dst, t) for t in ties]}
    if key is not None:
        out["key"] = key
    if own is not None:
        out["own"] = own
    return out


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="wordsents-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for mod, name, value in ((wordpack, "CORPUS_DIR", os.path.join(self.tmp, "corpus")),
                                 (wordstore, "WORDS_DIR", os.path.join(self.tmp, "words")),
                                 (wordstore, "_wall", no_clock),
                                 (wordgen, "reading_of", lambda code, head: {})):
            old = getattr(mod, name)
            setattr(mod, name, value)
            self.addCleanup(setattr, mod, name, old)
        self.addCleanup(lambda: [t.join(10) for t in list(wordstore._WARMING.values())])
        for cache in (wordstore._SCHED, wordstore._PACKS, wordstore._MEANINGS, wordstore._SOUNDS):
            cache.clear()
        F.italian(wordpack.path_for(*P)).close()

    def d(self):
        return wordstore.pair_dir(*P)

    def files(self, sub):
        try:
            return sorted(os.listdir(os.path.join(self.d(), sub)))
        except OSError:
            return []

    def raw(self, sid):
        with open(os.path.join(self.d(), "sentences", sid + ".json"), encoding="utf-8") as fh:
            return fh.read()

    def save(self, words, src=SRC, dst=DST, sid=None, now=T0):
        return WS.save(*P, {"src": src, "dst": dst, "words": words}, sid=sid, now=now)

    def rebuild(self, change):
        """The pack made again with other rules: `change(words)` edits the fixture's words before it is written."""
        path = wordpack.path_for(*P)
        captured = {}
        real = F.make

        def grab(p, lang, gloss, words, bands=None):
            captured["words"] = words
            return real(p, lang, gloss, words, bands)
        F.make = grab
        try:
            F.italian(path + ".probe").close()
        finally:
            F.make = real
        os.unlink(path + ".probe")
        words = json.loads(json.dumps(captured["words"]))
        change(words)
        os.unlink(path)
        F.make(path, "it", "en", words).close()
        wordstore._PACKS.clear()


class Saving(Base):
    def test_a_sentence_is_kept_apart_with_its_links(self):
        got = self.save([link("cane", "dog", ["dog"]), link("banca", "bench", ["bench"])])
        self.assertEqual(got["state"], "ok")
        sid = got["id"]
        self.assertRegex(sid, r"^[0-9a-f]{8}$")
        self.assertEqual(self.files("sentences"), [sid + ".json"])
        doc = json.loads(self.raw(sid))
        self.assertEqual((doc["src"], doc["dst"]), (SRC, DST))
        self.assertEqual([(w["form"], w["key"], w["meaning"]) for w in doc["words"]],
                         [("cane", "cane", "dog"), ("banca", "banca", "bench")])
        self.assertEqual(doc["words"][0]["ties"], [span(DST, "dog")])
        # held by what survives a rebuild: the word's key and the meaning's words, never a row number or a unit
        for w in doc["words"]:
            self.assertNotIn("unit", w)
            self.assertNotIn("id", w)
        # a pack word gets no schedule of its own from a sentence: it is drawn when the word comes
        self.assertEqual(self.files("schedule"), [])
        rows = WS.sentences(*P)["sentences"]
        self.assertEqual(len(rows), 1)
        self.assertEqual([(w["key"], w["unit"], w["state"]) for w in rows[0]["words"]],
                         [("cane", "cane", "ok"), ("banca", "banca|bench", "ok")])
        self.assertFalse(rows[0]["look"])

    def test_refused_without_a_word_or_a_meaning_or_with_a_tie_outside_the_translation(self):
        with self.assertRaisesRegex(wordstore.WordsError, "no word"):
            self.save([])
        with self.assertRaisesRegex(wordstore.WordsError, "meaning"):
            self.save([link("cane", "", ["dog"])])
        bad = link("cane", "dog", [])
        bad["ties"] = [[40, 3]]
        with self.assertRaisesRegex(wordstore.WordsError, "translation"):
            self.save([bad])
        with self.assertRaisesRegex(wordstore.WordsError, "sentence"):
            self.save([link("cane", "dog", ["dog"])], src="")
        self.assertEqual(self.files("sentences"), [])

    def test_another_meaning_typed_is_his_own_and_a_word_the_pack_does_not_teach_joins_your_words(self):
        src, dst = "Il cane mangia la pizza calda.", "The dog eats the hot pizza."
        got = self.save([link("cane", "hound", ["dog"], src, dst),
                         link("pizza", "pizza", ["pizza"], src, dst)], src, dst)
        doc = json.loads(self.raw(got["id"]))
        self.assertEqual([(w["form"], w["own"], bool(w.get("word_own"))) for w in doc["words"]],
                         [("cane", True, False), ("pizza", True, True)])
        # the word of his own is added as Add a word adds one (first in the next session, "Added by me")
        self.assertEqual(self.files("schedule"), ["pizza.json"])
        with open(os.path.join(self.d(), "schedule", "pizza.json"), encoding="utf-8") as fh:
            sched = json.load(fh)
        self.assertEqual(sched["added"]["meaning"], "pizza")
        self.assertEqual(sched["added"]["sentence"], src)
        self.assertTrue(sched["added"]["own"])
        rows = WS.sentences(*P)["sentences"][0]["words"]
        self.assertEqual([w["state"] for w in rows], ["ok", "ok"])

    def test_an_edit_keeps_its_id_and_its_first_date(self):
        sid = self.save([link("cane", "dog", ["dog"])])["id"]
        later = T0 + timedelta(hours=2)
        got = self.save([link("cane", "dog", ["dog"]), link("banca", "bench", ["bench"])], sid=sid, now=later)
        self.assertEqual(got["id"], sid)
        doc = json.loads(self.raw(sid))
        self.assertEqual(doc["made"][:16], "2026-12-21T10:00")
        self.assertEqual(doc["at"][:16], "2026-12-21T12:00")
        self.assertEqual(len(doc["words"]), 2)
        with self.assertRaisesRegex(wordstore.WordsError, "no such sentence"):
            self.save([link("cane", "dog", ["dog"])], sid="deadbeef")


class Rebuilt(Base):
    def test_a_pack_rebuilt_with_other_rules_keeps_every_sentence_and_its_links(self):
        a = self.save([link("cane", "dog", ["dog"]), link("banca", "bench", ["bench"])])["id"]
        src2, dst2 = "Il gatto corre nel parco.", "The cat runs in the park."
        b = self.save([link("gatto", "cat", ["cat"], src2, dst2), link("corre", "run", ["runs"], src2, dst2)],
                      src2, dst2, now=T0 + timedelta(minutes=1))["id"]
        before = {s: self.raw(s) for s in (a, b)}

        def change(words):
            for w in words:
                if w["key"] == "banca":          # bank and bench no longer split: one unit, the word itself
                    w["trans"] = [["bank", "bank", 3, 0], ["bench", "bench", 3, 0]]
                if w["key"] == "gatto":
                    w["rank"] = 900                # another rank, level, everything a rebuild may move
                    w["level"] = wordpack.level_of(900)
        self.rebuild(change)
        self.assertEqual({s: self.raw(s) for s in (a, b)}, before, "the files are untouched by a rebuild")
        rows = {r["id"]: r for r in WS.sentences(*P)["sentences"]}
        self.assertEqual([(w["key"], w["unit"], w["state"]) for w in rows[a]["words"]],
                         [("cane", "cane", "ok"), ("banca", "banca", "ok")])
        self.assertEqual([(w["key"], w["state"]) for w in rows[b]["words"]], [("gatto", "ok"), ("correre", "ok")])
        self.assertEqual(rows[a]["words"][0]["ties"], [span(DST, "dog")])

    def test_a_link_that_lost_its_meaning_or_its_word_is_kept_and_needs_a_look(self):
        a = self.save([link("cane", "dog", ["dog"]), link("banca", "bench", ["bench"])])["id"]
        src2, dst2 = "Il topo mangia il pane.", "The mouse eats the bread."
        b = self.save([link("topo", "mouse", ["mouse"], src2, dst2), link("pane", "bread", ["bread"], src2, dst2)],
                      src2, dst2, now=T0 + timedelta(minutes=1))["id"]

        def change(words):
            words[:] = [w for w in words if w["key"] != "topo"]         # the word gone from the pack
            for w in words:
                if w["key"] == "banca":
                    w["trans"] = [["bank", "bank", 3, 0]]                 # its meaning "bench" gone
        self.rebuild(change)
        got = WS.sentences(*P)
        rows = {r["id"]: r for r in got["sentences"]}
        self.assertEqual(got["look"], 2)
        self.assertTrue(rows[a]["look"] and rows[b]["look"])
        self.assertEqual([(w["form"], w["state"]) for w in rows[a]["words"]], [("cane", "ok"), ("banca", "look")])
        self.assertIn("bench", rows[a]["words"][1]["why"])
        self.assertEqual([(w["form"], w["state"]) for w in rows[b]["words"]], [("topo", "look"), ("pane", "ok")])
        self.assertIn("no longer", rows[b]["words"][0]["why"])
        # kept, never dropped: the link is still there with its meaning and ties
        self.assertEqual(rows[a]["words"][1]["meaning"], "bench")
        self.assertEqual(rows[a]["words"][1]["ties"], [span(DST, "bench")])
        # "needs a look" first
        self.assertEqual(len(got["sentences"]), 2)
        self.assertTrue(all(r["look"] for r in got["sentences"][:2]))
        # a link needing a look is never drawn: its word gets no sentence from it
        self.assertEqual(WS.candidates(*P, "banca"), [])
        self.assertEqual(len(WS.candidates(*P, "cane")), 1)


class Deleting(Base):
    def test_delete_one_and_delete_all_keep_every_schedule(self):
        wordstore.answer(*P, "cane", {"form": 2, "result": "right"}, T0 - timedelta(days=1))
        before = self.files("schedule")
        ids = [self.save([link("cane", "dog", ["dog"])], now=T0 + timedelta(minutes=i))["id"] for i in range(3)]
        plan = WS.delete_plan(*P, ids[0])
        self.assertEqual(plan["uids"], ["wordsent:it-en/" + ids[0]])
        self.assertEqual(WS.delete(*P, ids[0])["state"], "ok")
        self.assertEqual(self.files("sentences"), sorted(i + ".json" for i in ids[1:]))
        allp = WS.delete_all_plan(*P)
        self.assertEqual(allp["count"], 2)
        self.assertEqual(sorted(allp["uids"]), sorted("wordsent:it-en/" + i for i in ids[1:]))
        self.assertEqual(WS.delete_all(*P)["deleted"], 2)
        self.assertEqual(self.files("sentences"), [])
        self.assertEqual(self.files("schedule"), before)
        with self.assertRaisesRegex(wordstore.WordsError, "no such sentence"):
            WS.delete(*P, ids[0])


class Search(Base):
    def test_the_list_searches_both_sides_and_the_meanings(self):
        self.save([link("cane", "dog", ["dog"])])
        src2, dst2 = "Il gatto corre nel parco.", "The cat runs in the park."
        self.save([link("gatto", "cat", ["cat"], src2, dst2)], src2, dst2, now=T0 + timedelta(minutes=1))
        self.assertEqual([r["src"] for r in WS.sentences(*P, q="GATTO")["sentences"]], [src2])
        self.assertEqual([r["src"] for r in WS.sentences(*P, q="bench")["sentences"]], [SRC])
        self.assertEqual([r["src"] for r in WS.sentences(*P, q="dog")["sentences"]], [SRC])
        self.assertEqual(WS.sentences(*P)["count"], 2)
        # newest first
        self.assertEqual([r["src"] for r in WS.sentences(*P)["sentences"]], [src2, SRC])


class Proposal(Base):
    def test_the_words_the_pack_teaches_are_marked_and_their_meaning_proposed_from_the_translation(self):
        got = WS.analyse(*P, SRC, DST)
        words = {w["form"]: w for w in got["words"]}
        self.assertEqual([w["form"] for w in got["words"]], ["Il", "cane", "dorme", "sulla", "banca", "del", "parco"])
        self.assertTrue(words["cane"]["pack"] and words["banca"]["pack"])
        self.assertFalse(words["dorme"]["pack"])
        self.assertEqual((words["cane"]["proposed"]["meaning"], words["cane"]["proposed"]["ties"]),
                         ("dog", [span(DST, "dog")]))
        # banca has two units; the translation says bench
        self.assertEqual(words["banca"]["proposed"]["meaning"], "bench")
        self.assertEqual(sorted(u["unit"] for u in words["banca"]["units"]), ["banca|bank", "banca|bench"])
        self.assertIsNone(words["dorme"].get("proposed"))
        self.assertEqual([t["form"] for t in got["translation"]],
                         ["The", "dog", "sleeps", "on", "the", "park", "bench"])

    def test_every_language_is_cut_by_its_own_rules(self):
        F.persian(wordpack.path_for("fa", "en")).close()
        got = WS.analyse("fa", "en", "من کار می کنم.", "I work.")
        self.assertIn("می کنم", [w["form"] for w in got["words"]])       # the prefix written apart joins its word
        # cut as the pack's build cut (wordgen.mend_text, one character for one: «خو نه» joined, ة read ه): the word
        # ties to the pack's, and the page shows it as he wrote it (the integration, a0.8.5)
        typed = "گربة در خانه است."
        real = wordgen.mend_text
        wordgen.mend_text = lambda code, text, joins=None: (
            text.replace("گربة", "گربه") if code == "fa" else real(code, text, joins))
        try:
            got = WS.analyse("fa", "en", typed, "The cat is at home.")
        finally:
            wordgen.mend_text = real
        cat = next(w for w in got["words"] if w["at"] == typed.index("گربة"))
        self.assertEqual((cat["form"], cat["len"], cat["pack"], cat["head"]), ("گربة", 4, True, "گربه"))
        # the line is read as the card reads it: a name only the translation shows, from its letters
        seen = {}
        real_read = wordgen.sentence_reading

        def reading(code, text, *a, **kw):
            seen["other"] = kw.get("other")
            return real_read(code, text, *a, **kw)
        wordgen.sentence_reading = reading
        try:
            WS.analyse("fa", "en", "گربه مارکو است.", "It is Marco's cat.")
        finally:
            wordgen.sentence_reading = real_read
        self.assertEqual(seen["other"], "It is Marco's cat.")
        F.japanese(wordpack.path_for("ja", "en")).close()
        got = WS.analyse("ja", "en", "犬が好きです。", "I like dogs.")
        self.assertEqual(got["words"][0]["form"], "犬")
        self.assertTrue(got["words"][0]["pack"])
        self.assertTrue(all(w["len"] > 0 for w in got["words"]))


class Drawn(Base):
    """The generator's draw (the hooks, LAST): his sentences before every other kind, still at random."""

    def test_the_candidates_carry_his_meaning_and_ties(self):
        self.save([link("cane", "dog", ["dog"]), link("banca", "bench", ["bench"])])
        (c,) = WS.candidates(*P, "cane")
        self.assertEqual((c["src"], c["dst"], c["form"], c["at"], c["len"]), (SRC, DST, "cane", 3, 4))
        self.assertEqual(c["hit"], "dog")
        self.assertEqual(c["source"], WS.SOURCE)
        self.assertTrue(c["ref"].startswith("mine:"))
        self.assertEqual([x["trans"] for x in WS.candidates(*P, "banca|bench")], ["bench"])
        self.assertEqual(WS.candidates(*P, "banca|bank"), [])

    def review(self, key="cane"):
        return {"key": key, "head": key, "state": {"state": "review", "due": T0.isoformat(), "interval": 3,
                                                   "ease": 2.5, "reps": 3, "lapses": 0, "step": 0}, "history": []}

    def drawn(self, n=300, unit="cane", direction="comprehension", **settings):
        if settings:
            wordstore.set_settings(*P, settings)
        cfg = dict(wordstore.settings(*P), lang="it", gloss="en")
        c = wordstore._open_pack(*P)
        try:
            return [wordgen.make(c, unit, self.review(unit.split("|")[0]), cfg, set(), "seed%d" % i,
                                 direction=direction) for i in range(n)]
        finally:
            c.close()

    def test_the_draw_puts_his_first_and_still_varies(self):
        # one draw along one list: his sentence is the list's first place, so the likeliest sentence, and the
        # others still come (PICK_FALL ** place)
        self.save([link("cane", "dog", ["dog"])])
        got = collections.Counter(ex["sentence"] for ex in self.drawn())
        mine = [r for r in got if r.startswith("mine:")]
        self.assertEqual(len(mine), 1, got)
        self.assertGreater(got[mine[0]], max(n for r, n in got.items() if r != mine[0]), got)
        self.assertGreater(len(got), 3, "every kind still comes: %s" % got)
        self.assertLess(got[mine[0]], 300, got)

    def test_your_sentences_first_off_puts_them_among_the_others(self):
        self.save([link("cane", "dog", ["dog"])])
        self.assertTrue(wordstore.settings(*P).get("own_sentences_first", True), "on to begin with")
        on = collections.Counter(ex["sentence"][:5] for ex in self.drawn())
        off = collections.Counter(ex["sentence"][:5] for ex in self.drawn(own_sentences_first=False))
        self.assertGreater(on["mine:"], off["mine:"], (on, off))
        self.assertGreater(off["mine:"], 0, "off, still drawn: among the others")

    def test_the_card_of_his_sentence_is_his_meaning_and_ties(self):
        self.save([link("banca", "bench", ["bench"])])
        exs = [ex for ex in self.drawn(60, "banca|bench") if (ex["sentence"] or "").startswith("mine:")]
        self.assertTrue(exs)
        ex = exs[0]
        self.assertEqual(ex["origin"]["source"], "mine")
        self.assertIn("your own sentence", ex["origin"]["says"].lower())
        self.assertTrue(ex["origin"].get("mine"), "the id, for Edit…")
        self.assertIn("Your own sentence", ex["footnotes"])

    def test_a_meaning_he_typed_is_the_answer(self):
        self.save([link("cane", "hound", ["dog"], own=True)])
        exs = [ex for ex in self.drawn(80) if (ex["sentence"] or "").startswith("mine:")]
        self.assertTrue(exs)
        for ex in exs:
            self.assertEqual(ex["form"], 5)
            self.assertIn("hound", ex["accept"] or [ex.get("answer")], ex)

if __name__ == "__main__":
    unittest.main()
