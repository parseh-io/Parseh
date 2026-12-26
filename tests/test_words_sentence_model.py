# SPDX-License-Identifier: GPL-3.0-or-later
"""The builder's side of the optional sentence model (a0.8.5, TODOs/PROMPT-a0.8.5-words-sentence-model.md B, C and D;
docs/words.md "The sentence model").

    python3 -m unittest tests.test_words_sentence_model

The real builder, on the fixtures of tests/test_words_bridge.py (Persian-Italian with pivoted pairs and English's
material) and tests/test_outside_pack.py (Italian-English with Global Voices and Mizan), driven through the seam by
the made-up scorer of tests/fake_sentmodel.py: nothing is downloaded, no PyTorch, every store in a temporary tree.

- without the model a pack is what a0.8.4's rules built on the same fixtures (the tag's lib/, in a process of its own);
- B: a pivoted pair under the threshold is out (no card, no alignment), a direct pair of the same score stays;
- C: a higher band of one collection is drawn before a lower band of another, the group decides inside a band, a short
  pair is in the middle band; the ranking is made at the build, a fetch writes no score and the corpus's rows keep
  their groups;
- D: the model's links replace the statistical ones, a compound found in a sentence is one token in them;
- scores are kept, reused on a rebuild and asked again under a new pin; meta `model` and check `pivots_out`.
"""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
import test_words_bridge as TB                                 # noqa: E402
from test_outside_pack import GV_CREDIT, GV_FORNO, TATOEBA_FORNO, add_outside   # noqa: E402
from test_wordpack import FILLER_IT, Tree                      # noqa: E402
from fake_sentmodel import Fake                                # noqa: E402
import corpus                                                  # noqa: E402
import wordmodel                                               # noqa: E402
import wordpack                                                # noqa: E402
import wordsense                                               # noqa: E402

BASE_TAG = "a0.8.4"


def meta_of(c):
    return dict(c.execute("SELECT key, value FROM meta"))


# a table a0.8.5 adds that is empty in a pack built without an analyzer: the transliteration line's choices by the
# sentence (TODOs/PROMPT-a0.8.5-words-transliteration.md A, wordpack `choices`)
# and the list of sounds' tables (a0.8.5, KaamelDict: `listed`, the line's sounds; `dsound`, whose sound "In the
# dictionary" shows), written whatever the model; and a0.8.7's written entries (`wentry`, `wmeaning`), empty where the
# pair has no written file
SINCE_A084 = ("choice", "role", "dsound", "listed", "wentry", "wmeaning")

class FaIt(Tree):
    """fa-it built with a made-up model: every pair scores 0.85 but those named."""

    material = TB.Bridged.material

    def setUp(self):
        super().setUp()
        for p in (mock.patch.object(wordmodel, "THRESHOLD_MIN_SCORED", 5),):
            p.start()
            self.addCleanup(p.stop)

    def builder(self, english=True, model=None, again=False):
        if not again:
            self.material(english)
        b = wordpack._Builder("fa", "it", lambda *_a: None, None, None)
        b.missing = {} if english else {"sentences:fa-en": "no network", "sentences:en-it": "no network",
                                        "dictionary:en": "no network"}
        b.sm_choice = model if model is not None else False
        for p in (mock.patch.object(wordpack, "ALIGN_MIN_PAIRS", 8), mock.patch.object(wordpack, "ALIGN_MIN_FREE_MB", 0),
                  mock.patch.object(wordpack, "RULE_NO_MEANING_FEW", False),
                  mock.patch.object(wordsense, "FUNCTION_WORDS", 5)):
            p.start()
            self.addCleanup(p.stop)
        try:
            b.run(wordpack.path_for("fa", "it"))
        finally:
            b.model_close()
        c = wordpack.open("fa", "it")
        self.addCleanup(c.close)
        return b, c

    # -- B ------------------------------------------------------------------------------------------------------
    def test_b_a_pivoted_pair_under_the_threshold_is_out_and_a_direct_one_of_the_same_score_stays(self):
        fake = Fake(scores={(TB.PIVOT[0], TB.PIVOT[1]): 0.2, (TB.SCREENSHOT[0], TB.SCREENSHOT[1]): 0.2})
        b, c = self.builder(model=fake)
        m = json.loads(meta_of(c)["model"])
        # fa-it has a few dozen direct pairs: its threshold comes from its two English legs (all 0.85 here)
        self.assertEqual((m["used"], m["threshold_from"], m["threshold"]), (True, "english", 0.85), m)
        self.assertEqual(m["pivots_out"], 1, m)
        self.assertEqual(json.loads(meta_of(c)["check"])["pivots_out"], 1)
        srcs = {r[0] for r in c.execute("SELECT src FROM sent")}
        self.assertNotIn(TB.PIVOT[0], srcs)
        self.assertIn(TB.SCREENSHOT[0], srcs)
        # no alignment either: the pivots that trained the pair's model are ten, not eleven
        self.assertEqual(json.loads(meta_of(c)["has"])["aligned_pivots"], 10)
        # the legs' scores are kept in the legs' own corpora, the pivots' in the pair's
        for pair, want in ((("fa", "en"), True), (("en", "it"), True), (("fa", "it"), True)):
            s = sqlite3.connect(corpus.path_for(*pair))
            self.assertEqual(bool(s.execute("SELECT COUNT(*) FROM mscore").fetchone()[0]), want, pair)
            s.close()

    def test_b_without_the_model_the_pivot_stays(self):
        b, c = self.builder()
        self.assertIn(TB.PIVOT[0], {r[0] for r in c.execute("SELECT src FROM sent")})
        self.assertEqual(json.loads(meta_of(c)["has"])["aligned_pivots"], 11)
        self.assertEqual(json.loads(meta_of(c)["model"]), {"used": False, "why": "off"})
        self.assertEqual(json.loads(meta_of(c)["check"])["pivots_out"], 0)

    # -- D ------------------------------------------------------------------------------------------------------
    def test_d_the_models_links_replace_the_statistical_ones(self):
        # the made-up model links قهوه to "oggi" in the pair with no English: the statistical aligner said "caffè"
        fake = Fake(lexicon={"قهوه": "oggi"})
        b, _c = self.builder(model=fake)
        self.assertEqual(self.linked(b, TB.NO_ENGLISH[0], TB.NO_ENGLISH[1], None, "قهوه"), ["oggi"])
        b2, _c = self.builder()
        self.assertEqual(self.linked(b2, TB.NO_ENGLISH[0], TB.NO_ENGLISH[1], None, "قهوه"), ["caffè"])

    def linked(self, b, src, dst, en, word):
        toks = b.sent_toks(src)
        got = b.align_sentence(toks, dst, en, b.cpd_finds(toks), src=src)
        self.assertIsNotNone(got, (src, dst, en))
        keys, dt, links = got
        return sorted({dt[j][0] for i, j in links if keys[i] == word})

    def test_d_a_compound_is_one_token_in_the_links(self):
        fake = Fake(lexicon={"سفارش دادم": "ordinato"})
        b, _c = self.builder(model=fake)
        self.assertEqual(self.linked(b, TB.SCREENSHOT[0], TB.SCREENSHOT[1], None, "سفارش دادن"), ["ordinato"])
        asked = [it for items, _layer in fake.calls["links"] for it in items if it["a"] == TB.SCREENSHOT[0]]
        self.assertTrue(asked)
        groups = [[asked[0]["a"][s:e] for s, e in g] for g in asked[0]["a_spans"]]
        self.assertIn(["سفارش", "دادم."[:-1]], groups, groups)
        self.assertEqual(fake.calls["links"][0][1], wordmodel.MODEL_LAYER)
        # the pair's page: the meaning the model gives the compound in its own sentence
        self.assertTrue(fake.closed is False)          # a scorer the caller gave is the caller's to close

    def test_d_per_word_the_model_aligns_its_first_sentences_only(self):
        every = Fake()
        self.builder(model=every)
        one = Fake()
        with mock.patch.object(wordmodel, "MODEL_LINKS_PER_WORD", 1):
            b, _c = self.builder(model=one)
        asked = [sum(len(items) for items, _l in f.calls["links"]) for f in (every, one)]
        self.assertLess(asked[1], asked[0], asked)
        self.assertIsNone(b.model_ids)

    # -- kept, reused, asked again ----------------------------------------------------------------------------
    def test_scores_are_reused_on_a_rebuild_and_asked_again_under_a_new_pin(self):
        one = Fake(pin="fake-1")
        self.builder(model=one)
        asked = sum(len(x) for x in one.calls["score"])
        self.assertGreater(asked, 0)
        two = Fake(pin="fake-1")
        _b, c = self.builder(model=two, again=True)
        m = json.loads(meta_of(c)["model"])
        self.assertEqual(sum(len(x) for x in two.calls["score"]), 0, m)
        self.assertEqual(m["asked"]["scores"], 0, m)
        self.assertGreater(m["asked"]["scores_kept"], 0, m)
        self.assertEqual(two.calls["links"], [], "the links are kept too")
        three = Fake(pin="fake-2")
        _b, c = self.builder(model=three, again=True)
        self.assertGreater(sum(len(x) for x in three.calls["score"]), 0)
        s = sqlite3.connect(corpus.path_for("fa", "it"))
        self.assertEqual({r[0] for r in s.execute("SELECT DISTINCT pin FROM mscore")}, {"fake-2"})
        s.close()


    def test_a_rebuild_with_the_scores_kept_builds_the_same_pack(self):
        """A person who builds a pack again on a computer with the sentence model gets the pack the first build made:
        the second asks the model nothing ("scores": 0, "links": 0 in meta `model`'s `asked`) because the kept scores
        are read, and those are the scores the pack is made of -- the second model here would score the pivoted pair
        0.85 and keep it, the first scored it 0.2 and left it out.  Every table equal; meta equal but `built` and
        `model`'s `asked` and `seconds`, which say how the work was done."""
        def pack(c):
            out = {}
            for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"):
                out[t] = [tuple(r) for r in c.execute('SELECT * FROM "%s" ORDER BY rowid' % t)]
            meta = dict(out.pop("meta"))
            meta.pop("built", None)
            m = json.loads(meta.pop("model"))
            asked = m.pop("asked")
            m.pop("seconds", None)
            return out, meta, m, asked

        _b, c = self.builder(model=Fake(scores={(TB.PIVOT[0], TB.PIVOT[1]): 0.2}))
        first = pack(c)
        c.close()
        two = Fake(pin="fake-1")                        # the same pin; asked, it would keep the pivoted pair
        _b, c = self.builder(model=two, again=True)
        second = pack(c)
        self.assertEqual(sum(len(x) for x in two.calls["score"]), 0)
        self.assertGreater(first[3]["scores"], 0, first[3])
        self.assertEqual((second[3]["scores"], second[3]["links"]), (0, 0), second[3])
        self.assertEqual(second[3]["scores_kept"], first[3]["scores"] + first[3]["scores_kept"], second[3])
        self.assertNotIn(TB.PIVOT[0], {r[0] for r in c.execute("SELECT src FROM sent")})
        self.assertEqual(sorted(first[0]), sorted(second[0]))
        for t in sorted(first[0]):
            self.assertEqual(first[0][t], second[0][t], "table %s differs" % t)
        self.assertEqual(first[1], second[1])
        self.assertEqual(first[2], second[2])

    def test_a_stopped_build_keeps_what_it_scored_and_the_next_asks_only_the_rest(self):
        # B's step can be stopped and resumed: what was scored before Stop is kept, and the next build asks the rest
        import download

        class Stopping(Fake):
            def score(self, pairs):
                if len(self.calls["score"]) >= 2:
                    raise download.Cancelled()
                return super().score(pairs)
        with mock.patch.object(wordmodel, "SCORE_CHUNK", 5):
            first = Stopping()
            with self.assertRaises(download.Cancelled):
                self.builder(model=first)
            self.assertFalse(os.path.isfile(wordpack.path_for("fa", "it")))
            kept = 0
            for pair in (("fa", "en"), ("en", "it"), ("fa", "it")):
                s = sqlite3.connect(corpus.path_for(*pair))
                try:
                    kept += s.execute("SELECT COUNT(*) FROM mscore").fetchone()[0]
                except sqlite3.OperationalError:
                    pass
                s.close()
            self.assertEqual(kept, 10)
            again = Fake()
            _b, c = self.builder(model=again, again=True)
            m = json.loads(meta_of(c)["model"])
            self.assertEqual(m["asked"]["scores_kept"], 10, m)
            self.assertNotIn([], again.calls["score"])


class ItEn(Tree):
    """it-en with Global Voices (group 2) beside Tatoeba (group 0)."""

    def setUp(self):
        super().setUp()
        net = mock.patch("urllib.request.urlopen", side_effect=OSError("no network in this test"))
        net.start()
        self.addCleanup(net.stop)
        for p in (mock.patch.object(wordpack, "RULE_NO_MEANING_FEW", False),
                  mock.patch.object(wordpack, "RULE_LEVEL1_LENGTH", False),
                  mock.patch.object(wordmodel, "THRESHOLD_MIN_SCORED", 5)):
            p.start()
            self.addCleanup(p.stop)
        self.corpus("it", "en", list(TATOEBA_FORNO) + FILLER_IT, solos=[])
        add_outside("it", "en", [(s, d, "globalvoices", 2, "globalvoices:a:%d" % i, GV_CREDIT, 0)
                                 for i, (s, d) in enumerate(GV_FORNO)],
                    [("globalvoices", 2, "Global Voices", "CC BY 3.0", "pairs", {"name": "Global Voices",
                                                                                 "licence": "CC BY 3.0"})])

    def forno(self, model):
        c = self.build("it", "en", sentence_model=model)
        return [(s["src"], json.loads(s["origin"]).get("collection") or "tatoeba") for s in self.sents(c, "forno")], c

    def test_c_without_the_model_the_groups_rank_as_before(self):
        got, c = self.forno(False)
        self.assertEqual([x[1] for x in got], ["tatoeba"] * 3 + ["globalvoices"] * 2, got)

    def test_c_a_higher_band_of_one_collection_before_a_lower_band_of_another(self):
        # Tatoeba's two long forno sentences translated loosely (0.5), Global Voices' faithfully (0.95)
        scores = {TATOEBA_FORNO[0]: 0.5, TATOEBA_FORNO[1]: 0.5, TATOEBA_FORNO[2]: 0.5,
                  GV_FORNO[0]: 0.95, GV_FORNO[1]: 0.95}
        got, c = self.forno(Fake(scores=scores))
        # (Tatoeba's short one, last now, is not needed: a 4-word sentence only while a word is short of three)
        self.assertEqual(got, [(s, "globalvoices") for s, _d in GV_FORNO[::-1]] +
                         [(s, "tatoeba") for s, _d in TATOEBA_FORNO[:2]], got)
        m = json.loads(meta_of(c)["model"])
        self.assertEqual(m["bands"], [0.5, 0.85], m)  # the 5th percentile of these few direct pairs is a loose one

    def test_c_the_group_decides_inside_a_band(self):
        scores = {TATOEBA_FORNO[0]: 0.95, TATOEBA_FORNO[1]: 0.5, TATOEBA_FORNO[2]: 0.5,
                  GV_FORNO[0]: 0.95, GV_FORNO[1]: 0.95}
        got, _c = self.forno(Fake(scores=scores))
        self.assertEqual(got[0], (TATOEBA_FORNO[0][0], "tatoeba"), got)
        self.assertEqual([x[1] for x in got], ["tatoeba"] + ["globalvoices"] * 2 + ["tatoeba"], got)
        self.assertEqual(got[-1][0], TATOEBA_FORNO[1][0], got)

    def test_c_a_short_pair_is_in_the_middle_band(self):
        b = wordpack._Builder("it", "en", None, None, None)
        b.wm, b.gx, b.model_edges = wordmodel, wordsense.GlossIndex("en"), (0.6, 0.8)
        self.assertEqual(b.band_for("Il forno è molto caldo oggi.", "The oven is very hot today.", 0.1), 2)
        self.assertEqual(b.band_for("Il forno è molto caldo oggi.", "The oven is very hot today.", 0.9), 0)
        self.assertEqual(b.band_for("È caldo.", "It is hot.", 0.1), 1)
        self.assertEqual(b.band_for("È caldo.", "It is hot.", 0.99), 1)
        self.assertEqual(b.band_for("Il forno è molto caldo oggi.", "Hot.", 0.1), 1)

    def test_c_the_ranking_is_made_at_the_build_and_a_fetch_writes_no_score(self):
        path = corpus.path_for("it", "en")
        fresh = corpus.create(os.path.join(self.dirs["corpus"], "xx-en.db"))
        self.assertFalse({"mscore", "mlink"} & {r[0] for r in fresh.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'")})
        fresh.close()
        s = sqlite3.connect(path)
        before = (s.execute("SELECT * FROM pair ORDER BY id").fetchall(),
                  s.execute("SELECT * FROM xpair ORDER BY id").fetchall())
        s.close()
        self.forno(Fake(scores={GV_FORNO[0]: 0.95}))
        s = sqlite3.connect(path)
        after = (s.execute("SELECT * FROM pair ORDER BY id").fetchall(),
                 s.execute("SELECT * FROM xpair ORDER BY id").fetchall())
        self.assertEqual(before, after)
        self.assertGreater(s.execute("SELECT COUNT(*) FROM mscore").fetchone()[0], 0)
        s.close()

    def test_the_seam_says_why_the_model_was_not_used(self):
        c = self.build("it", "en", sentence_model=None)
        self.assertEqual(json.loads(meta_of(c)["model"]), {"used": False, "why": "not installed"})
        data = os.path.join(self.tmp.name, "fake.json")
        with open(data, "w") as f:
            json.dump({"pin": "env-1", "unknown": ["it"]}, f)
        fake_mod = sys.modules.get("fake_sentmodel")
        with mock.patch.dict(sys.modules, {"sentmodel": fake_mod}), \
                mock.patch.dict(os.environ, {"PARSEH_SENTMODEL_FAKE_DATA": data}):
            c = self.build("it", "en")
            self.assertEqual(json.loads(meta_of(c)["model"]), {"used": False, "why": "language not known: it"})
            with open(data, "w") as f:
                json.dump({"pin": "env-1"}, f)
            c = self.build("it", "en")
            m = json.loads(meta_of(c)["model"])
            self.assertEqual((m["used"], m["pin"]), (True, "env-1"), m)


@unittest.skipUnless(shutil.which("git") and os.path.isdir(os.path.join(ROOT, ".git")) or
                     os.path.isfile(os.path.join(ROOT, ".git")), "needs the repository's history")
class SameAsBefore(unittest.TestCase):
    """Without the model, the pack is what a0.8.4's builder (the tag's lib/) built on the same fixtures: every table
    row for row, and meta but for `rules` (5 now), `model` (new), `built`, check's new `pivots_out` and the shelf's
    `shelf_read` and `shelf_kept` (own books first, a0.8.5: these fixtures have no shelf). The meanings
    brief's rules (a0.8.5, tests/test_words_meanings.py) are switched off here, and its two new tables, `meaning`
    and `dentry`, are left out of the comparison."""

    SCRIPT = r"""
import json, os, sys
root = sys.argv[1]
sys.path.insert(0, os.path.join(root, "lib"))
import wordpack, wordsense
wordpack.ALIGN_MIN_PAIRS, wordpack.ALIGN_MIN_FREE_MB, wordpack.RULE_NO_MEANING_FEW = 8, 0, False
wordsense.FUNCTION_WORDS = 5
for mod, rule in ((wordsense, "RULE_EXPLANATION_HEAD"), (wordsense, "RULE_MEANING_AT_WORD"),
                  (wordsense, "RULE_SHOWN_DICTIONARY"), (wordsense, "RULE_ONE_SENTENCE"),
                  (wordsense, "RULE_UNITS_BY_DISTANCE"), (wordpack, "RULE_PACK_ENTRIES")):
    if hasattr(mod, rule):
        setattr(mod, rule, False)   # a0.8.5's meanings brief changes the pack on purpose (its own tests)
kw = {"sentence_model": False} if "sentence_model" in wordpack.build.__code__.co_varnames else {}
wordpack.build(sys.argv[2], sys.argv[3], say=lambda *a: None, **kw)
"""

    def tree(self, lib_from):
        t = tempfile.mkdtemp(prefix="parseh-same-")
        self.addCleanup(shutil.rmtree, t, True)
        if lib_from == "here":
            shutil.copytree(os.path.join(ROOT, "lib"), os.path.join(t, "lib"),
                            ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copy(os.path.join(ROOT, "VERSION"), t)
        else:
            arch = subprocess.run(["git", "-C", ROOT, "archive", lib_from, "lib", "VERSION"], check=True,
                                  stdout=subprocess.PIPE).stdout
            subprocess.run(["tar", "-x", "-C", t], input=arch, check=True)
        for d in ("corpus", "dict", "arasaac", "mt", "books", "videos", "words", "config"):
            os.makedirs(os.path.join(t, d), exist_ok=True)
        return t

    def material(self, t):
        """tests/test_words_bridge.py's fa-it material, written into the tree `t`."""
        import lookup
        with mock.patch.object(corpus, "CORPUS_DIR", os.path.join(t, "corpus")), \
                mock.patch.object(lookup, "DICT_DIR", os.path.join(t, "dict")):
            fixture = TB.Bridged("material")
            fixture.material(True)

    def build(self, t, code, gloss):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        env.pop("PARSEH_SENTMODEL_FAKE", None)
        r = subprocess.run([sys.executable, "-I", "-c", self.SCRIPT, t, code, gloss], env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=600)
        self.assertEqual(r.returncode, 0, r.stderr.decode()[-3000:])
        c = sqlite3.connect(os.path.join(t, "corpus", "%s-%s.words.db" % (code, gloss)))
        self.addCleanup(c.close)
        return c

    @staticmethod
    def dump(c):
        out = {}
        for (name,) in c.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"):
            if name in ("meaning", "dentry"):
                continue
            rows = c.execute("SELECT * FROM %s" % name).fetchall()
            if name == "meta":
                m = dict(rows)
                for k in ("rules", "model", "built", "shelf_read", "shelf_kept", "line_words"):
                    m.pop(k, None)         # (shelf_read, shelf_kept: what the build read of the shelf, a0.8.5;
                                           # line_words: the line's count of words, a0.8.5's seven points, A7)
                ch = json.loads(m.get("check") or "{}")
                ch.pop("pivots_out", None)
                m["check"] = ch
                rows = sorted(m.items(), key=lambda kv: kv[0])
            out[name] = sorted(rows, key=repr)
        return out

    def outside_material(self, t):
        """Italian-English with Global Voices and Mizan beside Tatoeba (tests/test_outside_pack.py's), in `t`."""
        from test_wordpack import make_corpus
        with mock.patch.object(corpus, "CORPUS_DIR", os.path.join(t, "corpus")):
            make_corpus(corpus.path_for("it", "en"), "it", list(TATOEBA_FORNO) + FILLER_IT, solos=[])
            add_outside("it", "en", [(s, d, "globalvoices", 2, "globalvoices:a:%d" % i, GV_CREDIT, 0)
                                     for i, (s, d) in enumerate(GV_FORNO)] +
                        [(s + " Davvero.", d + " Really.", "mizan", 3, "mizan:%d" % i, None, 0)
                         for i, (s, d) in enumerate(GV_FORNO + TATOEBA_FORNO[:2])],
                        [("globalvoices", 2, "Global Voices", "CC BY 3.0", "pairs", {"name": "Global Voices",
                                                                                     "licence": "CC BY 3.0"})])

    def test_without_the_model_it_en_with_other_collections_is_what_a084_built(self):
        old, new = self.tree(BASE_TAG), self.tree("here")
        self.outside_material(old)
        self.outside_material(new)
        a, b = self.dump(self.build(old, "it", "en")), self.dump(self.build(new, "it", "en"))
        self.assertEqual(sorted(a), sorted(set(b) - set(SINCE_A084)))
        for name in SINCE_A084:
            self.assertFalse(b.get(name), name)
        for name in a:
            self.assertEqual(a[name], b[name], name)
        self.assertGreater(len(a["sent"]), 20)

    def test_without_the_model_fa_it_is_what_a084_built(self):
        old, new = self.tree(BASE_TAG), self.tree("here")
        self.material(old)
        self.material(new)
        a, b = self.dump(self.build(old, "fa", "it")), self.dump(self.build(new, "fa", "it"))
        self.assertEqual(sorted(a), sorted(set(b) - set(SINCE_A084)))
        for name in SINCE_A084:
            self.assertFalse(b.get(name), name)
        # the line's gaps (`reading`) are the seven points' (a0.8.5, PACK_RULES 6): the line reads more of the
        # words, so fewer rows; every other table as a0.8.4 built it
        self.assertLessEqual(len(b["reading"]), len(a["reading"]))
        for name in a:
            if name != "reading":
                self.assertEqual(a[name], b[name], name)
        self.assertGreater(len(a["sent"]), 20)


if __name__ == "__main__":
    unittest.main()
