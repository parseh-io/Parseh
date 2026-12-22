# SPDX-License-Identifier: GPL-3.0-or-later
"""lib/wordgen.py: the Words door's exercises and the typed-answer judge.

Every form is produced from a pack made by hand (tests/words_fixture.py) and
parsed by the studio's own parser, as a deck item is (decks._examine) and as a
page is (mdparser.parse with the footnotes)."""
import collections
import json
import os
import re
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import words_fixture as F                                      # noqa: E402
import decks                                                   # noqa: E402
import mdparser                                                # noqa: E402
import wordgen                                                 # noqa: E402

LEARNING = {"state": {"state": "learning", "step": 0, "due": None}, "history": []}
MATURE = {"state": {"state": "review", "interval": 40, "ease": 2.5, "due": None, "reps": 6}, "history": []}


def errors_of(ex, code):
    """The parser's complaints about one generated exercise: alone (as a deck
    item) and with its footnotes (as a page draws it)."""
    _md, block, errs, problem = decks._examine(ex["markdown"], code)
    out = list(errs) + ([problem] if problem and problem not in errs else [])
    _fm, blocks = mdparser.parse(decks._front(code) + ex["markdown"] + "\n\n" + ex["footnotes"] + "\n")
    for b in blocks:
        out += b.get("errors") or []
    if [b["type"] for b in blocks] != ["exercise"]:
        out.append("not one block: %r" % [b["type"] for b in blocks])
    if not re.search(r"\[\^o\]", ex["markdown"]):
        out.append("no origin footnote")
    return out


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="wordgen-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(shutil.rmtree, self.tmp, True)          # before the build: a failed one leaves nothing
        self.pack = F.italian(os.path.join(self.tmp, "it.db"))
        self.addCleanup(self.pack.close)                         # (run first: cleanups run last-in first-out)
        self.cfg = {"lang": "it", "gloss": "en"}

    def make(self, unit, sched=None, seed="s", cfg=None, **kw):
        return wordgen.make(self.pack, unit, sched, dict(self.cfg, **(cfg or {})), kw.pop("known", set()),
                            seed, **kw)

    def find(self, form, unit, sched=None, cfg=None, **kw):
        """The first seed that gives `form` (forms drawn at random among the allowed)."""
        seen = set()
        for i in range(200):
            ex = self.make(unit, sched, "seed%d" % i, cfg, **kw)
            seen.add(ex["form"])
            if ex["form"] == form:
                return ex
        self.fail("form %d never drawn for %s (drawn: %s)" % (form, unit, sorted(seen)))


class Forms(Base):
    def check(self, ex):
        # the typed blank and translate-sentence are the parser's own since a0.8.0's lanes were merged:
        # a complaint about them is a failure, never a skip
        self.assertIn("translate-sentence", mdparser.EXERCISE_TYPES)
        errs = errors_of(ex, "it")
        self.assertEqual(errs, [], ex["markdown"])

    def test_1_bank_cloze_new_word(self):
        ex = self.make("cane")
        self.assertEqual((ex["form"], ex["graded"], ex["direction"]), (1, "auto", "production"))
        self.assertRegex(ex["markdown"], r"(?m)^text: \[\S.* \[\[w\]\] .*\S\]\{tl\}$")
        self.assertRegex(ex["markdown"], r"(?m)^- \[w\] \[can[ei]\]\{tl\}$")
        self.assertEqual(len(re.findall(r"^- \[ \] ", ex["markdown"], re.M)), 3)
        self.check(ex)

    def test_2_typed_cloze_learning_has_the_hints(self):
        ex = self.make("cane", LEARNING)
        self.assertEqual(ex["form"], 2)
        self.assertIn("answer-mode: typed", ex["markdown"])
        self.assertIn("hint: first-letter", ex["markdown"])
        self.assertRegex(ex["markdown"], r"\*\*dogs?\*\*")    # the matched gloss word
        self.assertIn("image: images/arasaac-2317.png", ex["markdown"])
        self.assertEqual(ex["hint"]["first"], "c")
        self.assertIn({"cane": "cani", "cani": "cane"}[ex["answer"]], ex["near"])   # another form: try again
        self.assertIn("cagnolino", ex["near"])             # a synonym: try again
        self.check(ex)

    def test_2_typed_cloze_mature_has_no_hint(self):
        # a0.8.3, fixes.md 14: a mature word's cloze keeps the marked word and the first letter (never the picture);
        # with RULE_MATURE_CLOZE_HINT off it has neither, as in a0.8.2
        ex = self.find(2, "cane", MATURE, {"full_sentence": False})
        for hint in ("hint: first-letter", "**"):
            self.assertIn(hint, ex["markdown"])
        self.assertNotIn("image:", ex["markdown"])
        self.check(ex)
        self.addCleanup(setattr, wordgen, "RULE_MATURE_CLOZE_HINT", wordgen.RULE_MATURE_CLOZE_HINT)
        wordgen.RULE_MATURE_CLOZE_HINT = False
        ex = self.find(2, "cane", MATURE, {"full_sentence": False})
        for hint in ("hint:", "**", "image:"):
            self.assertNotIn(hint, ex["markdown"])
        self.check(ex)

    def test_3_build_the_sentence_only_when_on(self):
        for i in range(60):
            self.assertNotEqual(self.make("cane", MATURE, "s%d" % i)["form"], 3)
        ex = self.find(3, "cane", MATURE, {"build_sentence": True})
        rows = re.findall(r"^- \[(\d+)\] \[([^\]]*)\]\{tl\}$", ex["markdown"], re.M)
        self.assertEqual(" ".join(t for _n, t in rows), ex["answer"])
        self.check(ex)

    def test_4_full_sentence(self):
        ex = self.find(4, "cane", MATURE)
        self.assertEqual(ex["graded"], "self")
        self.assertIn(":::exercise translate-sentence", ex["markdown"])
        self.assertRegex(ex["markdown"], r"(?m)^text: .+$")
        self.assertRegex(ex["markdown"], r"(?m)^- \[x\] \[.+\]\{tl\}$")
        self.check(ex)

    def test_4_full_sentence_accepts_every_human_translation(self):
        # a0.8.0 review, point 12: the pack's `alt` holds the corpus's other translations of the gloss sentence
        ex = self.find(4, "cane", MATURE)
        other = "Il cagnolino dorme sopra il divano rosso." if "divano" in ex["answer"] else "Altra frase umana qui."
        self.pack.execute("INSERT INTO alt VALUES (?, ?)", (re.search(r"(?m)^text: (.*)$", ex["markdown"]).group(1)
                                                             .replace("**", ""), other))
        self.pack.commit()
        again = self.find(4, "cane", MATURE)
        self.assertIn("- [x] [%s]{tl}" % other, again["markdown"])
        self.assertIn(wordgen.fold_text(other, "it"), again["accept"])
        self.assertEqual(len(again["accept"]), len(set(again["accept"])))
        self.check(again)

    def test_5_meaning_choice(self):
        ex = self.make("cane", LEARNING, direction="comprehension")
        self.assertEqual(ex["form"], 5)
        # the word is a coloured piece of the one sentence run, never **bold** (shown as asterisks in a run)
        self.assertRegex(ex["markdown"], r"\[\[I \[can[ei]\]\{crimson\} abbaiano")
        self.assertNotIn("**", ex["markdown"])
        self.assertEqual(re.findall(r"^- \[x\] (.*)$", ex["markdown"], re.M), ["dog"])
        self.assertEqual(ex["judge_lang"], "en")
        self.check(ex)

    def test_5_the_right_meaning_is_the_one_the_sentence_carries(self):
        # lane E saw "bank" offered on the park's banca, whose translation said "bench": the right answer
        # is the sentence's own translation, and the word's other translation is never a wrong one
        import decks
        seen = set()
        for i in range(60):
            ex = self.make("banca", LEARNING, "m%d" % i, direction="comprehension")
            if ex["form"] != 5:
                continue
            right = re.findall(r"^- \[x\] (.*)$", ex["markdown"], re.M)
            wrong = re.findall(r"^- \[ \] (.*)$", ex["markdown"], re.M)
            src = re.search(r"\[\[(.*)\]\]\[\^o\]", ex["markdown"]).group(1)
            want = {"bank": ["bank"], "bench": ["bench"]}[ex["trans"]]
            self.assertEqual(right, want, src)
            self.assertFalse({"bank", "bench"} & set(wrong), wrong)
            self.assertNotEqual(ex["trans"], "", "an unsorted sentence carries no meaning to choose")
            seen.add(ex["trans"])
            html = decks.render_item({"lang": "it"}, {"markdown": ex["markdown"], "footnotes": ex["footnotes"]},
                                     lambda p: None)
            self.assertNotIn("**", html)
            self.assertIn('class="seg-colour', html)
        self.assertEqual(seen, {"bank", "bench"})

    def test_pictures_not_on_this_disk_are_never_shown(self):
        # a pack names its words' pictograms; a device that has not fetched them shows none
        for i in range(30):
            ex = self.make("mela", None, "h%d" % i, cfg={"pictured": []}, direction="comprehension")
            self.assertNotIn("arasaac-", ex["markdown"] + ex["footnotes"])
            self.assertNotIn("[^p]", ex["markdown"])
        self.assertIn("arasaac-2317", self.make("cane", LEARNING, cfg={"pictured": [2317]})["markdown"])
        self.assertNotIn("arasaac-", self.make("cane", LEARNING, cfg={"pictured": [2400]})["markdown"])

    def test_6_gloss_card_typed_flip_and_reversed(self):
        ex = self.make("cavallo")
        self.assertEqual(ex["form"], 6)
        self.assertIn("answer-mode: typed", ex["markdown"])
        self.assertIn("text: [[[w]]]{tl}", ex["markdown"])
        self.check(ex)
        flip = self.make("cavallo", cfg={"cards": "flip"})
        self.assertEqual((flip["form"], flip["graded"]), (6, "self"))
        self.assertIn("card-type: vocab", flip["markdown"])
        self.assertIn("direction: reverse", flip["markdown"])
        self.check(flip)
        rev = self.make("cavallo", direction="comprehension")
        self.assertEqual((rev["form"], rev["judge_lang"]), (6, "en"))
        self.assertIn("- [w] horse", rev["markdown"])
        self.check(rev)

    def test_6_reversed_with_several_meanings_lists_each(self):
        # banca, new: its sorted sentences may introduce it, so leave them all out
        # (both are a dictionary line's: a0.8.3, fixes.md 7, shows a word alone by its dictionary's lines only)
        self.pack.execute("UPDATE trans SET dict_sense = 0 WHERE key = 'banca'")
        ex = self.make({"key": "banca", "exclude": ["bank", "bench"]}, None, direction="comprehension")
        self.assertEqual(ex["form"], 6, "unsorted sentences never introduce a word")
        self.assertEqual(re.findall(r"^- \[w\] (.*)$", ex["markdown"], re.M), ["bank", "bench"])
        self.check(ex)

    def test_7_picture_card(self):
        ex = self.find(7, "mela")
        self.assertIn("image: images/arasaac-2500.png", ex["markdown"])
        self.assertIn("[^p]", ex["markdown"])
        self.assertIn("ARASAAC", ex["footnotes"])
        self.assertEqual(ex["origin"]["source"], "pictogram")
        self.check(ex)
        flip = self.find(7, "mela", cfg={"cards": "flip"})
        self.assertIn("card-type: vocab", flip["markdown"])
        self.assertIn("front-image: images/arasaac-2500.png", flip["markdown"])
        self.check(flip)

    def test_8_picture_choice_both_ways(self):
        shapes = set()
        for i in range(80):
            ex = self.make("mela", None, "p%d" % i, direction="comprehension")
            if ex["form"] != 8:
                continue
            shapes.add("pictures" if "Which picture" in ex["markdown"] else "words")
            pics = [int(x) for x in re.findall(r"arasaac-(\d+)\.png", ex["markdown"])]
            self.assertNotIn(9999, pics)                   # flagged violence
            self.assertNotIn(2321, pics)                   # flagged sex
            self.check(ex)
        self.assertEqual(shapes, {"pictures", "words"})


class Help(Base):
    """A5: a sentence's harder word, glossed on a tap where the sentence is drawn as written."""
    SOFA = {"word": "divano", "gloss": "sofa, couch", "side": "after", "nth": 0}

    def drawn(self, form, sched, cfg=None, direction=None):
        """(with the harder word's sentence, without) of `form`, over many seeds."""
        got = {}
        for i in range(300):
            ex = self.make("cane", sched, "h%d" % i, cfg, direction=direction)
            if ex["form"] != form:
                continue
            got["divano" in ex["markdown"] + (ex.get("answer") or "")] = ex
            if len(got) == 2:
                break
        self.assertEqual(set(got), {True, False}, "form %d" % form)
        return got[True], got[False]

    def test_blanks_and_meaning_choice_carry_the_help(self):
        for form, sched, cfg, direction in ((1, None, None, None), (2, LEARNING, {"typed": True}, None),
                                            (5, LEARNING, None, "comprehension")):
            with_, without = self.drawn(form, sched, cfg, direction)
            self.assertEqual(with_["help"], [self.SOFA], form)
            self.assertEqual(without["help"], [], form)
            # never one of the wrong answers: a tap would name that option
            self.assertNotIn("divano", re.sub(r"(?m)^text:.*$|^prompt:.*$", "", with_["markdown"]))
            self.assertNotIn("sofa, couch", re.sub(r"(?m)^prompt:.*$", "", with_["markdown"]))
            # it is no hint for the word asked: the hint stays as it was
            self.assertNotIn("divano", json.dumps(with_["hint"]))

    def test_build_and_full_sentence_have_none(self):
        # build the sentence: its pieces are the controls; the full sentence: the target sentence is the answer
        with_, _ = self.drawn(3, MATURE, {"build_sentence": True})
        self.assertEqual(with_["help"], [])
        with_, _ = self.drawn(4, MATURE)
        self.assertEqual(with_["help"], [])

    def test_help_of_counts_the_side_and_the_occurrence(self):
        src = "Il re vede il re e il cane del re."
        s = {"src": src, "at": src.index("cane"), "len": 4,
             "help": json.dumps([{"key": "re", "at": src.index("re", 6), "len": 2, "gloss": "king"},
                                 {"key": "re", "at": src.rindex("re"), "len": 2, "gloss": "king"}])}
        self.assertEqual(wordgen.help_of(s), [
            {"key": "re", "word": "re", "gloss": "king", "side": "before", "nth": 1},
            {"key": "re", "word": "re", "gloss": "king", "side": "after", "nth": 0}])
        # no meaning, or a pack without the column: nothing
        self.assertEqual(wordgen.help_of(dict(s, help=json.dumps([{"key": "re", "at": 3, "len": 2,
                                                                       "gloss": ""}]))), [])
        self.assertEqual(wordgen.help_of({"src": src, "at": 0, "len": 2}), [])


class Rules(Base):
    def test_distractors_never_a_synonym_nor_a_form_of_the_answer(self):
        for i in range(60):
            ex = self.make("cane", None, "d%d" % i)
            bank = re.findall(r"^- \[ \] \[([^\]]*)\]\{tl\}$", ex["markdown"], re.M)
            self.assertEqual(len(bank), 3)
            for w in bank:
                self.assertNotIn(w, ("cagnolino", "cane", "cani"))
        for i in range(60):
            ex = self.make("cane", MATURE, "m%d" % i, direction="comprehension")
            wrong = re.findall(r"^- \[ \] (.*)$", ex["markdown"], re.M)
            self.assertNotIn("puppy", wrong)
            self.assertNotIn("dog", wrong)

    def test_distractors_same_topic_and_part_of_speech_first(self):
        ex = self.make("correre", LEARNING, cfg={"typed": False})
        bank = set(re.findall(r"^- \[ \] \[([^\]]*)\]\{tl\}$", ex["markdown"], re.M))
        # the motion verbs, written in the answer's inflection where they have one
        self.assertEqual(bank, {"cammino", "salto", "nuoto"})

    def test_distractors_of_similar_rarity(self):
        # the specification, "Distractors": of similar rarity.  A word with no topic and no part of speech is
        # set against the words nearest its rank (by steps of 25), whatever the draw
        import random
        ranks = sorted(r for (r,) in self.pack.execute("SELECT rank FROM word WHERE rank IS NOT NULL"))
        self.assertGreater(len(ranks), 6)
        for at in (ranks[0], ranks[len(ranks) // 2], ranks[-1]):
            for i in range(20):
                word = {"key": "zz-none", "head": "zz-none", "pos": "", "rank": at}
                got = wordgen._distractors(self.pack, word, 3, random.Random(i))
                self.assertEqual(len(got), 3)
                far = {k: abs(r - at) // 25 for k, r in self.pack.execute("SELECT key, rank FROM word")}
                taken = max(far[k] for _v, k in got)
                left = [far[k] for k in far if k not in {k for _v, k in got}]
                self.assertLessEqual(taken, min(left), (at, got))

    def test_pivot_never_full_sentence_nor_built(self):
        tat = [r[0] for r in self.pack.execute("SELECT ref FROM sent WHERE key='cane' AND source=1")]
        for i in range(60):
            ex = self.make("cane", MATURE, "v%d" % i, cfg={"build_sentence": True}, avoid=set(tat))
            self.assertEqual(ex["sentence"], "pivot:1-2-3")
            self.assertIn(ex["form"], (2,))
            self.assertIn("through French", ex["footnotes"])
            # a0.8.0 review, point 7: the middle sentence's author, and every language by its name
            self.assertIn("#2 by carla (French)", ex["footnotes"])
            self.assertEqual(ex["origin"]["via_name"], "French")
            self.assertEqual([t["name"] for t in ex["origin"]["tatoeba"]], ["Italian", "French", "English"])

    def test_the_origin_sheet_names_a_middle_by_name_and_an_author_not_kept(self):
        o = wordgen.origin_of({"source": 4, "ref": "pivot:5-6-7", "origin": json.dumps(
            {"via": "deu", "mid": "Der Hund schläft.", "tatoeba": [
                {"no": 5, "by": "ann", "lang": "fa"}, {"no": 6, "by": None, "lang": "deu"},
                {"no": 7, "by": "", "lang": "en"}]})})
        self.assertEqual(o["via_name"], "German")
        self.assertIn("(German)", o["says"])
        note = wordgen._note(o)
        self.assertIn("through German: Der Hund schläft.", note)
        self.assertIn("#5 by ann (Persian)", note)
        self.assertIn("#6 by an author not known (German)", note)
        self.assertIn("#7 (English)", note)              # '': Tatoeba names nobody, nothing to say

    def test_the_origin_sheet_says_a_chunk_came_from_a_book_or_a_video(self):
        for kind, place, says, where in (("video", "1.0", "your own video", "line 2, chunk 1"),
                                         ("book", "12", "your own book", "chunk 12")):
            o = wordgen.origin_of({"source": 3, "ref": "chunk:x:%s" % place, "origin": json.dumps(
                {"source": "chunk", "kind": kind, "book": "Un titolo", "slug": "x", "place": place})})
            self.assertIn(says, o["says"])
            self.assertEqual(o["place"], where)
            # after the full stop of "says" the place begins as a sentence does (driven in the app, a0.8.1 lane G:
            # "… with the meaning you saved. the video Mi vídeo, line 2, chunk 1.")
            # a book's chunk number is not said in the note (a0.8.5's look-and-use review): a learner does not know
            # it; the origin keeps it (`place` above)
            shown = "" if kind == "book" else ", " + where
            self.assertIn("you saved. The %s Un titolo%s." % (kind, shown), wordgen._note(o))

    def test_blocked_and_lowest_source(self):
        refs = [r[0] for r in self.pack.execute("SELECT ref FROM sent WHERE key='cane'")]
        for i in range(30):
            ex = self.make("cane", LEARNING, "b%d" % i, avoid={refs[0], refs[1]})
            self.assertNotIn(ex["sentence"], refs[:2])
            ex = self.make("cane", LEARNING, "c%d" % i, cfg={"lowest_source": 3})
            self.assertFalse(ex["sentence"].startswith("pivot:"))

    def test_a_review_draws_another_sentence(self):
        first = self.make("cane", LEARNING, "r")
        hist = dict(LEARNING, history=[{"ref": first["sentence"], "at": "2026-12-01T10:00:00+01:00"}])
        again = self.make("cane", hist, "r")
        self.assertNotEqual(again["sentence"], first["sentence"])

    def test_known_words_preferred(self):
        known = {"ho", "visto", "un", "nero", "ieri", "sera"}
        ex = self.make("cane", LEARNING, "k", known=known)
        self.assertEqual(ex["sentence"], "tatoeba:1002-5002")

    def test_typed_off_keeps_forms_1_and_5_and_flips_cards(self):
        off = {"typed": False}
        self.assertEqual(self.make("cane", LEARNING, cfg=off)["form"], 1)
        for i in range(30):
            self.assertIn(self.make("cane", MATURE, "t%d" % i, cfg=off)["form"], (1,))
        card = self.make("cavallo", cfg=off)
        self.assertEqual((card["form"], card["graded"]), (6, "self"))

    def test_a_usage_note_is_no_meaning_and_a_gloss_line_gives_each_of_its_glosses(self):
        # lane G on the owner's Persian: را was a card "What does را mean?" whose answer to type was
        # "Follows certain nouns being used adverbially, or as an exclamation"
        self.pack.execute("DELETE FROM trans WHERE key = 'mela'")
        self.pack.execute("UPDATE word SET gloss = 'Used to mark the direct object' WHERE key = 'mela'")
        for i in range(30):
            # no picture of it on this disk (with one, the word alone is a picture card)
            ex = self.make("mela", None, "u%d" % i, direction="comprehension", cfg={"pictured": []})
            self.assertIsNone(ex)
        self.pack.execute("UPDATE word SET gloss = 'apple; fruit of the apple tree' WHERE key = 'mela'")
        ex = self.make("mela", None, "u", direction="comprehension", cfg={"pictured": []})
        self.assertEqual(ex["form"], 6)
        self.assertIn("apple", ex["accept"])

    def test_pictures_setting_and_sensitive_flags(self):
        self.assertNotIn("image:", self.make("cane", cfg={"pictures": False})["markdown"])
        # cavallo's only single-name pictogram is flagged: never shown
        for i in range(30):
            self.assertNotIn("9999", self.make("cavallo", None, "x%d" % i)["markdown"])
        import getarasaac
        bits = (1 << getarasaac.FLAGS.index("violence")) | (1 << getarasaac.FLAGS.index("sex"))
        self.assertEqual(wordgen.SENSITIVE, bits)

    def test_reading_and_transliteration_as_the_cards_have_them(self):
        old = wordgen.reading_of
        wordgen.reading_of = lambda code, head: {"reading": "kana-of-" + head, "translit": "rom-" + head}
        self.addCleanup(setattr, wordgen, "reading_of", old)
        card = self.make("cavallo", cfg={"cards": "flip"})
        self.assertIn("reading: kana-of-cavallo", card["markdown"])
        self.assertIn("transliteration: rom-cavallo", card["markdown"])
        self.assertEqual(errors_of(card, "it"), [])
        self.assertNotIn("rom-", self.make("cavallo", cfg={"cards": "flip", "reading": "off"})["markdown"])
        choice = self.make("cane", LEARNING, direction="comprehension")
        self.assertNotIn("explanation-correct", choice["markdown"])
        choice = self.make("cane", LEARNING, direction="comprehension", cfg={"reading": "always"})
        self.assertIn("explanation-correct: cane: kana-of-cane · rom-cane", choice["markdown"])

    def test_origin_names_tatoeba_numbers_and_licence(self):
        ex = self.make("cane", LEARNING, "o", avoid={"pivot:1-2-3"})
        self.assertRegex(ex["footnotes"], r"Tatoeba #\d+ by ann, #\d+ by bob; CC BY 2\.0 FR\.")
        self.assertEqual(ex["origin"]["source"], "tatoeba")
        self.assertEqual(ex["origin"]["licence"], "CC BY 2.0 FR")

    def test_added_word_uses_the_learners_meaning_and_sentence(self):
        added = {"head": "zanzara", "added": {"at": "2026-12-03T09:00:00+01:00", "meaning": "mosquito",
                                             "sentence": "Una zanzara mi ha punto stanotte."},
                 "state": {"state": "new"}, "history": []}
        ex = self.make("zanzara", added)
        self.assertEqual(ex["form"], 1)
        self.assertIn("[Una [[w]] mi ha punto stanotte.]{tl}", ex["markdown"])
        self.assertTrue(ex["sentence"].startswith("own:"))
        self.assertIn("Added by you on 2026-12-03", ex["origin"]["says"])
        self.assertEqual(errors_of(ex, "it"), [])
        bare = dict(added, added=dict(added["added"], sentence=""))
        card = self.make("zanzara", bare)
        self.assertEqual(card["form"], 6)
        self.assertIn("mosquito", card["markdown"])
        self.assertIsNone(self.make("zanzara", None))


    def test_a_pair_the_learner_typed_is_named_as_theirs(self):
        # the specification, "Origin and storage": "A pair or a sentence the learner typed is named as
        # theirs" -- a meaning they typed is never "the dictionary's" (a0.8.0 review, point 10)
        at = "2026-12-03T09:00:00+01:00"
        typed = {"head": "zanzara", "added": {"at": at, "meaning": "mosquito", "sentence": ""},
                 "state": {"state": "new"}, "history": []}
        card = self.make("zanzara", typed)
        self.assertEqual(card["form"], 6)
        self.assertEqual(card["origin"]["source"], "added")
        self.assertNotIn("dictionary", card["origin"]["says"])
        self.assertIn("typed by you", card["origin"]["says"])
        self.assertIn("typed by you", card["footnotes"])          # Keep this one's footnote says the same
        own_sentence = dict(typed, added=dict(typed["added"], sentence="Una zanzara mi ha punto stanotte."))
        ex = self.make("zanzara", own_sentence)
        self.assertEqual(ex["origin"]["says"],
                         "Added by you on 2026-12-03. A sentence and its meaning, both typed by you.")
        self.assertIn("both typed by you", ex["footnotes"])
        # a word of the door's own, with a meaning the learner typed: the sentence is Tatoeba's, the meaning
        # theirs, and where the exercise shows that meaning the sheet says whose it is
        cavallo = {"head": "cavallo", "added": {"at": at, "meaning": "steed", "sentence": "", "own": True},
                   "state": {"state": "new"}, "history": []}
        card = self.make("cavallo", cavallo, cfg={"cards": "flip"})
        self.assertIn("typed by you", card["origin"]["says"])
        # a meaning tapped among the door's: the dictionary's, as before
        chosen = {"head": "cavallo", "added": {"at": at, "meaning": "horse", "sentence": "", "own": False},
                  "state": {"state": "new"}, "history": []}
        self.assertIn("from the dictionary", self.make("cavallo", chosen, cfg={"cards": "flip"})["origin"]["says"])
        # a file written before the page said: judged by the meaning (not the door's: the learner's)
        self.assertTrue(wordgen.own_meaning({"meaning": "steed"}, [{"trans": "horse", "shown": "horse"}]))
        self.assertFalse(wordgen.own_meaning({"meaning": "Horse"}, [{"trans": "horse", "shown": "horse"}]))


    def test_a_word_kept_on_form_1(self):
        # the specification, "Typed answers": "Where typing the target script is a barrier, the learner can
        # keep a word on form 1" -- production stays on the bank cloze whatever the word's stage; its cards
        # are flip cards; comprehension is unchanged (a0.8.0 review, point 5)
        kept = {"on": True, "at": "2026-12-03T09:00:00+01:00"}
        for stage in (LEARNING, MATURE):
            for i in range(30):
                ex = self.make("cane", dict(stage, form1=kept), "k%d" % i, {"build_sentence": True})
                self.assertEqual(ex["form"], 1, ex["markdown"])
        self.assertEqual(self.make("cane", dict(LEARNING, form1=dict(kept, on=False)))["form"], 2)
        self.assertEqual(self.make("cane", dict(LEARNING, form1=kept), direction="comprehension")["form"], 5)
        card = self.make("cavallo", dict(LEARNING, form1=kept))
        self.assertEqual((card["form"], card["graded"]), (6, "self"))
        self.assertIn("card-type: vocab", card["markdown"])


class Review(Base):
    """The independent review of a0.8.0 (lane M): the source cap, the trust order, the pictograms
    setting, the picture card's card and a mature word's harder distractors."""

    def test_the_lowest_source_holds_back_the_word_alone(self):
        # "A setting caps how far down the list the door may go".  The scale is 1-6 since the improvements
        # brief's 5.2: 5 is a sentence nobody translated, and 6 "The word alone: the dictionary's gloss, or
        # an ARASAAC pictogram" -- forms 6, 7 and 8
        for lowest in (1, 2, 3, 4, 5):
            for direction in ("production", "comprehension"):
                for i in range(30):
                    for key in ("mela", "cavallo"):           # no sentence: a gloss and a pictogram
                        self.assertIsNone(self.make(key, None, "w%d" % i, {"lowest_source": lowest},
                                                    direction=direction), (key, lowest, direction))
                    ex = self.make("cane", None, "w%d" % i, {"lowest_source": lowest}, direction=direction)
                    self.assertNotIn(ex["form"], (6, 7, 8), (lowest, direction))
        # rank 6, set or the default (wordgen.ALONE): the word alone is still taught
        self.assertEqual(wordgen.ALONE, 6)
        for cfg in (None, {"lowest_source": 6}):
            self.assertEqual(self.find(7, "mela", cfg=cfg)["form"], 7)
            self.assertEqual(self.find(8, "mela", cfg=cfg, direction="comprehension")["form"], 8)

    def test_the_sources_along_one_list(self):
        # a0.8.5 (own books first B; the owner reversed "the most trusted source that has something for the word"):
        # the sentence is drawn along one list -- his books and videos (a chunk), the collections a person
        # translated, Wiktionary -- the first most often, each of the others sometimes; one shown lately falls to the
        # end of the list; the same seed, the same sentence
        refs = [r[0] for r in self.pack.execute("SELECT ref FROM sent WHERE key='cane' AND source=1 ORDER BY id")]
        self.pack.execute("UPDATE sent SET source = 2 WHERE ref = ?", (refs[1],))
        self.pack.execute("UPDATE sent SET source = 3 WHERE ref = ?", (refs[2],))
        known = {"ho", "visto", "un", "nero", "ieri", "sera", "i", "abbaiare", "tutta", "la", "notte"}
        for sched in (None, LEARNING, MATURE):
            for direction in ("production", "comprehension"):
                got = collections.Counter(self.make("cane", sched, "t%d" % i, known=known, direction=direction)
                                          ["sentence"] for i in range(300))
                self.assertGreater(got[refs[2]], got[refs[0]], (sched, direction, got))
                self.assertGreater(got[refs[0]], got[refs[1]], (sched, direction, got))
                self.assertGreater(got[refs[1]], 0, (sched, direction, got))
                one = self.make("cane", sched, "same", known=known, direction=direction)["sentence"]
                self.assertEqual(self.make("cane", sched, "same", known=known, direction=direction)["sentence"], one)
        # the chunk shown in the last answer: last in the list, the Tatoeba pair first
        hist = dict(LEARNING, history=[{"ref": refs[2], "at": "2026-12-02T10:00:00+01:00"}])
        got = collections.Counter(self.make("cane", hist, "h%d" % i, known=known)["sentence"] for i in range(300))
        self.assertEqual(got.most_common(1)[0][0], refs[0], got)
        self.assertLess(got[refs[2]], got[refs[1]], got)
        # without the Tatoeba pair and the chunk, the Wiktionary example
        ex = self.make("cane", LEARNING, "t", known=known, avoid={refs[0], refs[2]})
        self.assertEqual(ex["sentence"], refs[1])

    def test_pictograms_as_hints_off_keeps_the_picture_forms(self):
        # the setting is "Pictograms as hints": it takes the picture off forms 1, 2 and 5, and leaves
        # forms 7 and 8 (where the picture IS the question) to a word that has one
        off = {"pictures": False}
        for i in range(30):
            for sched, d in ((None, "production"), (LEARNING, "production"), (LEARNING, "comprehension")):
                ex = self.make("cane", sched, "h%d" % i, off, direction=d)
                self.assertNotIn("image:", ex["markdown"])
                self.assertIsNone(ex["hint"]["picture"])
        self.assertIn("image: images/arasaac-2500.png", self.find(7, "mela", cfg=off)["markdown"])
        self.assertEqual(self.find(8, "mela", cfg=off, direction="comprehension")["form"], 8)

    def test_7_flip_card_is_a_flashcard_with_a_front_image(self):
        # the specification's table: form 7 is drawn as "`flashcard` with `front-image`"
        flip = self.find(7, "mela", cfg={"cards": "flip"})
        self.assertNotIn("card-type: jolly", flip["markdown"])
        self.assertIn("\nfront-image: images/arasaac-2500.png\n", flip["markdown"])
        self.assertIn("\nback: [mela]{tl}\n", flip["markdown"])
        self.assertEqual(errors_of(flip, "it"), [])
        self.assertEqual((flip["graded"], flip["answer"]), ("self", "mela"))

    def test_mature_words_get_harder_distractors(self):
        # "5 Meaning choice, harder distractors" for a mature word: a look-alike word (pane beside
        # cane) of the same part of speech, where a learning word's are simply of its topic
        mature, learning = [], []
        for i in range(40):
            ex = self.make("cane", MATURE, "m%d" % i, direction="comprehension")
            self.assertEqual(ex["form"], 5)
            mature.append(set(re.findall(r"^- \[ \] (.*)$", ex["markdown"], re.M)))
            ex = self.make("cane", LEARNING, "m%d" % i, direction="comprehension")
            learning.append(set(re.findall(r"^- \[ \] (.*)$", ex["markdown"], re.M)))
        self.assertTrue(all("bread" in m for m in mature), mature)
        self.assertFalse(any("bread" in m for m in learning), learning)
        # never another part of speech while the same one has enough (the verbs stay out)
        self.assertFalse(any(m & {"to run", "run", "walk", "jump", "swim"} for m in mature), mature)

    def test_a_right_to_left_gloss_has_its_word_highlighted(self):
        # "The matched gloss word highlighted in the gloss sentence, as a hint on forms 1 and 2": a
        # Persian or Arabic gloss line is one right-to-left run, where bold is not read; the word is
        # coloured inside it, as a meaning choice colours the target word
        import wordspage
        c = F.make(os.path.join(self.tmp, "en-fa.db"), "en", "fa", [
            F.W("dog", 50, [("سگ", "سگ", 3)], pos="noun", gloss="سگ", sents=[
                F.S("The dog sleeps in the garden.", "سگ در باغ می‌خوابد.", "dog", "سگ", "سگ")]),
            F.W("cat", 55, [("گربه", "گربه", 3)], pos="noun", gloss="گربه"),
            F.W("bird", 56, [("پرنده", "پرنده", 3)], pos="noun", gloss="پرنده"),
            F.W("fish", 57, [("ماهی", "ماهی", 3)], pos="noun", gloss="ماهی")])
        self.addCleanup(c.close)
        cfg = {"lang": "en", "gloss": "fa"}
        new = wordgen.make(c, "dog", None, cfg, set(), "s")
        learning = wordgen.make(c, "dog", LEARNING, cfg, set(), "s")
        # (a0.8.3, fixes.md 14: a mature word's cloze keeps the marked word; with the rule off it has none)
        self.addCleanup(setattr, wordgen, "RULE_MATURE_CLOZE_HINT", wordgen.RULE_MATURE_CLOZE_HINT)
        wordgen.RULE_MATURE_CLOZE_HINT = False
        mature = wordgen.make(c, "dog", MATURE, dict(cfg, full_sentence=False), set(), "s")
        self.assertEqual((new["form"], learning["form"], mature["form"]), (1, 2, 2))
        for ex in (new, learning):
            self.assertIn("[[[[سگ]{crimson} در باغ می‌خوابد.]]]{no-bold}", ex["markdown"])
            self.assertEqual(ex["hint"]["gloss_hit"], "سگ")
            self.assertEqual(errors_of(ex, "en"), [])
            self.assertIn('data-color="crimson">سگ</span>', wordspage.render("en", ex))
        self.assertNotIn("{crimson}", mature["markdown"])                # no hint once mature
        self.assertIn("[سگ در باغ می‌خوابد.]{rtl}", mature["markdown"])
        # the coloured line is drawn right to left on an English page: its full stop at its end
        html = wordspage.render("en", new)
        run = re.search(r'<span class="fa [^"]*"([^>]*)>(?:<span[^>]*>)?سگ', html)
        self.assertIsNotNone(run, html)
        self.assertIn('dir="rtl"', run.group(1))
        self.assertNotIn('dir="ltr"', run.group(1))


class Solo(Base):
    """Sentences with no translation (source 5, the a0.8.0 improvements' workstream 5): the cue is the word's
    meaning; never the full sentence or the built one; every word tapped; a translated sentence first; the
    "lowest source" holds them back at 4; the origin sheet says the meaning is the dictionary's."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="wordgen-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(shutil.rmtree, self.tmp, True)          # before the build: a failed one leaves nothing
        gatto_solo = F.SOLO("Il gatto dorme vicino alla finestra.", "gatto", 7010, "lucia",
                            help=[("finestra", "window")])
        words = F.solo_words()
        self.pack = F.italian(os.path.join(self.tmp, "it.db"), extra=words)
        self.addCleanup(self.pack.close)
        self.cfg = {"lang": "it", "gloss": "en"}
        # gatto: a translated pair and a sentence with no translation
        self.pack.execute("INSERT INTO sent (key, trans, source, src, dst, form, at, len, hit, level, words, whole, "
                          "ref, origin, others, help) VALUES ('gatto', '', 5, ?, '', 'gatto', 3, 5, '', 1, 6, 0, "
                          "'solo:7010', ?, '[]', '')", (gatto_solo["src"], json.dumps(gatto_solo["origin"])))
        self.pack.commit()

    def test_a_new_word_with_one_meaning_gets_a_bank_cloze_cued_by_its_meaning(self):
        ex = self.make("forno")
        self.assertEqual((ex["form"], ex["sentence"][:5]), (1, "solo:"), "it may introduce the word")
        self.assertEqual(ex["cue"], ["oven"])
        self.assertIn("The word means: [oven]{no-bold}", ex["markdown"])
        self.assertEqual(errors_of(ex, "it"), [], ex["markdown"])

    def test_typed_cloze_and_meaning_choice(self):
        ex = self.make("forno", LEARNING, "t")
        self.assertEqual((ex["form"], ex["cue"]), (2, ["oven"]))
        ch = self.make("forno", None, "m", direction="comprehension")
        self.assertEqual((ch["form"], ch["answer"]), (5, "oven"), "the meaning is the dictionary's one")
        self.assertEqual(errors_of(ch, "it"), [], ch["markdown"])

    def test_every_word_of_it_is_tapped_for_its_meaning(self):
        ex = self.make("forno", seed="x")
        got = {h["word"]: h["gloss"] for h in ex["help"]}
        if ex["sentence"] == "solo:7001":
            self.assertEqual(got, {"Metto": "I put", "torta": "cake", "caldo": "hot", "adesso": "now"})
        else:
            self.assertEqual(got, {"nonna": "grandmother", "vecchio": "old"})

    def test_several_meanings_review_only_with_every_meaning_as_the_cue(self):
        new = self.make("riva", None, "n")
        self.assertNotEqual(new["form"], 1, "an unsorted sentence never introduces the word")
        self.assertIsNone(new["sentence"])
        ex = self.make("riva", LEARNING, "l")
        self.assertEqual((ex["form"], ex["sentence"]), (2, "solo:7003"))
        # a0.8.3, fixes.md 16: the dictionary's gloss is the cue; with RULE_CUE_GLOSS off, every meaning as in a0.8.2
        self.assertEqual(ex["cue"], ["shore"])
        self.assertIn("The word means: [shore]{no-bold}", ex["markdown"])
        self.addCleanup(setattr, wordgen, "RULE_CUE_GLOSS", wordgen.RULE_CUE_GLOSS)
        wordgen.RULE_CUE_GLOSS = False
        ex = self.make("riva", LEARNING, "l")
        self.assertEqual(sorted(ex["cue"]), ["bank", "shore"])
        self.assertIn("The word means: [%s]{no-bold}" % "; ".join(ex["cue"]), ex["markdown"])
        wordgen.RULE_CUE_GLOSS = True
        ch = self.make("riva", LEARNING, "c", direction="comprehension")
        self.assertEqual(ch["form"], 1, "no meaning choice: nothing says which meaning it has")

    def test_never_the_full_sentence_nor_the_built_one(self):
        for i in range(60):
            for key in ("forno", "riva"):
                ex = self.make(key, MATURE, "f%d" % i, cfg={"build_sentence": True})
                self.assertIn(ex["form"], (1, 2), (key, ex["form"]))

    def test_a_translated_sentence_is_drawn_most_often(self):
        # a0.8.5 (own books first B): a sentence with no translation is the last source of the list: drawn sometimes,
        # the translated pair most often -- and first again once the solo one was shown lately
        solo = [x[0] for x in self.pack.execute("SELECT ref FROM sent WHERE key='gatto' AND source=5")]
        for sched in (None, LEARNING, MATURE):
            got = collections.Counter((self.make("gatto", sched, "g%d" % i)["sentence"] or "") for i in range(200))
            top = got.most_common(1)[0][0]
            self.assertFalse(top.startswith("solo:"), (sched, got))
            if sched is not None:
                self.assertTrue(any(k.startswith("solo:") for k in got), (sched, got))

    def test_an_earlier_collection_is_drawn_more_often(self):
        o = json.dumps({"source": "solo", "collection": "commonvoice", "group": 2, "licence": "CC0",
                        "sense": "one", "credit": "Mozilla Common Voice"})
        self.pack.execute("UPDATE sent SET origin = ?, ref = 'cv:abc' WHERE ref = 'solo:7001'", (o,))
        self.pack.commit()
        got = collections.Counter(self.make("forno", LEARNING, "o%d" % i)["sentence"] for i in range(300))
        self.assertGreater(got["solo:7002"], got["cv:abc"], got)
        self.assertGreater(got["cv:abc"], 0, got)
        hist = dict(LEARNING, history=[{"ref": "solo:7002", "at": "2026-12-01T10:00:00+01:00"}])
        got = collections.Counter(self.make("forno", hist, "p%d" % i)["sentence"] for i in range(300))
        self.assertGreater(got["cv:abc"], got["solo:7002"], ("shown lately: to the end of the list", got))
        ex = self.make("forno", LEARNING, "o", avoid={"solo:7002"})
        self.assertEqual(ex["sentence"], "cv:abc", "the later collection where the earlier has nothing")
        self.assertIn("Mozilla Common Voice", ex["origin"]["says"])
        self.assertEqual(ex["origin"]["licence"], "CC0")
        self.assertIn("Mozilla Common Voice", ex["footnotes"])

    def test_the_lowest_source_at_4_draws_none(self):
        for i in range(30):
            for key in ("forno", "riva"):
                for d in ("production", "comprehension"):
                    self.assertIsNone(self.make(key, LEARNING, "w%d" % i, {"lowest_source": 4}, direction=d))
            self.assertFalse(self.make("gatto", LEARNING, "w%d" % i, {"lowest_source": 4})["sentence"]
                             .startswith("solo:"))
        # at 5 they are drawn, and the word alone is not
        self.assertEqual(self.make("forno", None, "five", {"lowest_source": 5})["form"], 1)
        self.assertIsNone(self.make("cavallo", None, "five", {"lowest_source": 5}))

    def test_the_origin_sheet(self):
        ex = self.make("forno", seed="x")
        o = ex["origin"]
        self.assertEqual((o["source"], o["collection"], o["licence"]), ("solo", "tatoeba", "CC BY 2.0 FR"))
        self.assertEqual(o["says"], "A sentence a person wrote on Tatoeba, with no translation: the meaning "
                                    "shown is the dictionary's.")
        self.assertEqual(o["tatoeba"][0]["no"], int(ex["sentence"].split(":")[1]))
        self.assertRegex(ex["footnotes"], r"Tatoeba #700[12] by (lucia|marco); CC BY 2\.0 FR")


class StudyPageWords(Base):
    """The a0.8.0 UI review (lane U1): what an exercise says over it, the asked word marked, choices alike."""

    def test_every_form_says_what_it_asks(self):
        self.assertEqual(self.make("cane")["label"], "Choose the missing word")
        self.assertEqual(self.make("cane", LEARNING)["label"], "Type the missing word")
        self.assertEqual(self.find(4, "cane", MATURE)["label"], "Translate the sentence")
        self.assertEqual(self.find(3, "cane", MATURE, cfg={"build_sentence": True})["label"], "Build the sentence")
        self.assertEqual(self.make("cane", LEARNING, direction="comprehension")["label"], "Choose the meaning")
        self.assertEqual(self.make("cavallo")["label"], "Type the word")
        self.assertEqual(self.make("cavallo", direction="comprehension")["label"], "Type the meaning")
        self.assertEqual(self.make("cavallo", cfg={"cards": "flip"})["label"], "Recall the word")
        self.assertEqual(self.make("cavallo", cfg={"cards": "flip"}, direction="comprehension")["label"],
                         "Recall the meaning")
        self.assertEqual(self.find(7, "mela")["label"], "Type the word for the picture")
        self.assertEqual(self.find(7, "mela", cfg={"cards": "flip"})["label"], "Name the picture")
        shapes = set()
        for i in range(80):
            ex = self.make("mela", None, "p%d" % i, direction="comprehension")
            if ex["form"] == 8:
                shapes.add(ex["label"])
        self.assertEqual(shapes, {"Choose the picture", "Choose the word for the picture"})

    def test_the_asked_word_is_in_colour_in_every_language(self):
        # the meaning typed: "What does cavallo mean?" -- the word in colour, as a meaning choice marks it
        ex = self.make("cavallo", direction="comprehension")
        self.assertIn("What does [[[cavallo]{crimson}]] mean? Type it in English.", ex["markdown"])
        self.assertEqual(errors_of(ex, "it"), [])
        for i in range(80):
            ex = self.make("mela", None, "p%d" % i, direction="comprehension")
            if ex["form"] == 8 and "Which picture" in ex["markdown"]:
                self.assertIn("Which picture is [[[mela]{crimson}]]?", ex["markdown"])
                break
        else:
            self.fail("no picture choice of pictures drawn")
        tmp = tempfile.mkdtemp(prefix="wordgen-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(shutil.rmtree, tmp, True)
        c = F.persian(os.path.join(tmp, "fa.db"))
        self.addCleanup(c.close)
        for key in ("گربه", "نان"):                       # words with no sentence: form 6 every time
            ex = wordgen.make(c, key, None, {"lang": "fa", "gloss": "en"}, set(), "q", direction="comprehension")
            self.assertEqual(ex["form"], 6)
            self.assertIn("What does [[[%s]{crimson}]] mean?" % key, ex["markdown"])
            self.assertEqual(errors_of(ex, "fa"), [])
            html = decks.render_item({"lang": "fa"}, {"markdown": ex["markdown"], "footnotes": ""}, lambda p: None)
            self.assertRegex(html, r'class="seg-colour[^"]*"[^>]*>%s<' % key)

    def test_options_give_nothing_away_by_their_look(self):
        T = wordgen.tidy_options
        self.assertEqual(T(["bread.", "cat", "Grandmother", "dog"], "en"), ["bread", "cat", "grandmother", "dog"])
        # most start with a capital (a sentence's first word, matched by its bank): the case is kept
        self.assertEqual(T(["Cane", "Gatto", "Topo", "pane"], "it"), ["Cane", "Gatto", "Topo", "pane"])
        # German writes its nouns with a capital; an acronym and "I" keep theirs
        self.assertEqual(T(["Brot.", "Katze", "Hund", "laufen"], "de"), ["Brot", "Katze", "Hund", "laufen"])
        self.assertEqual(T(["CEO", "cat", "dog", "I do"], "en"), ["CEO", "cat", "dog", "I do"])
        # the end punctuation of every script, and a value that is no text (a pictogram's id) passes
        self.assertEqual(T(["گربه؟", "سگ.", "نان"], "fa"), ["گربه", "سگ", "نان"])
        self.assertEqual(T(["いぬ。", "ねこ", "うま！"], "ja"), ["いぬ", "ねこ", "うま"])
        self.assertEqual(T(["कुत्ता।", "बिल्ली"], "hi"), ["कुत्ता", "बिल्ली"])
        self.assertEqual(T([2317, 2400], "it"), [2317, 2400])
        # what the generator puts in a choice: no option ends in a full stop, none the odd capital
        for i in range(30):
            ex = self.make("cane", LEARNING, "o%d" % i, direction="comprehension")
            opts = re.findall(r"^- \[[x ]\] (.*)$", ex["markdown"], re.M)
            self.assertFalse([o for o in opts if o[-1:] in ".!?;:"], opts)
            self.assertFalse([o for o in opts if o[:1].isupper() and o[1:2].islower()], opts)


class OtherLanguages(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="wordgen-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_persian_rtl_and_the_joiner(self):
        c = F.persian(os.path.join(self.tmp, "fa.db"))
        self.addCleanup(c.close)
        ex = wordgen.make(c, "میکنم", None, {"lang": "fa", "gloss": "en"}, set(), "s")
        self.assertEqual(ex["form"], 1)
        self.assertIn("[من این کار را [[w]] امروز.]{tl}", ex["markdown"])
        self.assertEqual(errors_of(ex, "fa"), [])
        self.assertEqual(wordgen.judge("fa", ex["accept"], [], "میکنم"), "right")
        self.assertEqual(wordgen.judge("fa", ex["accept"], [], "می‌کنم"), "right")
        self.assertEqual(wordgen._gl("سگ", wordgen.languages.get_or_default("fa")), "[سگ]{rtl}")

    def test_japanese_unspaced(self):
        c = F.japanese(os.path.join(self.tmp, "ja.db"))
        self.addCleanup(c.close)
        ex = wordgen.make(c, "犬", None, {"lang": "ja", "gloss": "en"}, set(), "s")
        self.assertIn("text: [[[w]]は庭で寝ています。]{tl}", ex["markdown"])
        self.assertEqual(errors_of(ex, "ja"), [])
        self.assertEqual(wordgen.judge("ja", ["犬は庭で寝ています"], [], "犬は 庭で 寝ています。"), "right")
        # BUILD THE SENTENCE in an unspaced language (a0.8.0 review, point 11): its segments, cut as its
        # corpus was (here, with no dictionary, by the pack's own forms), joined with nothing between them
        built = None
        for i in range(60):
            m = wordgen.make(c, "犬", MATURE, {"lang": "ja", "gloss": "en", "build_sentence": True,
                                                "typed": False}, set(), "j%d" % i)
            if m["form"] == 3:
                built = m
                break
        self.assertIsNotNone(built, "form 3 never drawn for a Japanese sentence")
        rows = re.findall(r"^- \[(\d+)\] \[([^\]]*)\]\{tl\}$", built["markdown"], re.M)
        pieces = [t for _n, t in sorted(rows, key=lambda r: int(r[0]))]
        self.assertEqual("".join(pieces), "犬は庭で寝ています。")
        self.assertEqual(pieces[0], "犬")
        self.assertGreaterEqual(len(pieces), 3)
        self.assertEqual(errors_of(built, "ja"), [])
        self.assertEqual(wordgen.build_pieces(c, "ja", "犬と猫とパン。"), ["犬", "と", "猫", "と", "パン。"])
        # a long sentence is not "short": more than BUILD_MAX_WORDS segments
        self.assertGreater(len(wordgen.build_pieces(c, "ja", "犬と猫と鼠とパンと犬と猫と鼠とパン。")),
                           wordgen.BUILD_MAX_WORDS)

    def test_the_target_sentence_has_its_reading_and_transliteration(self):
        # the specification's modifiers: "The reading or transliteration of the target sentence, where the
        # language has one"; the blank never says the answer (a0.8.0 review, point 4)
        old = wordgen.sentence_tokens
        self.addCleanup(setattr, wordgen, "sentence_tokens", old)

        def ja(code, text):
            words = [("犬", "いぬ"), ("は", "は"), ("庭", "にわ"), ("で", "で"), ("寝ています", "ねています")]
            out, at = [], 0
            for w, r in words:
                i = text.find(w, at)
                out.append((i, i + len(w), r, ""))
                at = i + len(w)
            return out
        wordgen.sentence_tokens = ja
        c = F.japanese(os.path.join(self.tmp, "ja.db"))
        self.addCleanup(c.close)
        ex = wordgen.make(c, "犬", None, {"lang": "ja", "gloss": "en"}, set(), "s")
        self.assertIn("reading: ＿＿ は にわ で ねています。", ex["markdown"])
        self.assertNotIn("いぬ", ex["markdown"])                       # the blank's reading is not given
        self.assertEqual(errors_of(ex, "ja"), [])
        html = decks.render_item({"lang": "ja"}, {"markdown": ex["markdown"], "footnotes": ex["footnotes"]}, None)
        self.assertIn('class="ex-said ex-said-reading"', html)
        choice = wordgen.make(c, "犬", LEARNING, {"lang": "ja", "gloss": "en"}, set(), "s", direction="comprehension")
        self.assertIn("reading: いぬ は にわ で ねています。", choice["markdown"])   # nothing to hide there
        self.assertEqual(errors_of(choice, "ja"), [])
        off = wordgen.make(c, "犬", None, {"lang": "ja", "gloss": "en", "reading": "off"}, set(), "s")
        self.assertNotIn("reading:", off["markdown"])

        def fa(code, text):
            sounds = {"سگ": "sag", "من": "man", "در": "dar", "خانه": "xāne", "خواب": "xāb", "است.": "ast"}
            out, at = [], 0
            for w in text.split():
                i = text.find(w, at)
                out.append((i, i + len(w), "", sounds.get(w, "")))
                at = i + len(w)
            return out
        wordgen.sentence_tokens = fa
        p = F.persian(os.path.join(self.tmp, "fa.db"))
        self.addCleanup(p.close)
        ex = wordgen.make(p, "سگ", None, {"lang": "fa", "gloss": "en"}, set(), "s")
        self.assertIn("transliteration: ___ man dar xāne xāb ast.", ex["markdown"])
        self.assertNotIn("sag", ex["markdown"])
        # the line whole comes after the answer, never before it (the phase-2 review's B 20)
        self.assertEqual(ex["after"].get("translit"), "sag man dar xāne xāb ast.")
        self.assertEqual(errors_of(ex, "fa"), [])
        html = decks.render_item({"lang": "fa"}, {"markdown": ex["markdown"], "footnotes": ex["footnotes"]}, None)
        self.assertIn('<p class="ex-said ex-card-transliteration" dir="ltr">___ man dar xāne xāb ast.</p>', html)
        self.assertIn("ex-translit-switch", html)                     # Hide transliterations hides it
        # a Latin script has none to give, whatever the dictionary says
        wordgen.sentence_tokens = lambda code, text: [(0, len(text), "", "rom")]
        it = F.italian(os.path.join(self.tmp, "it.db"))
        self.addCleanup(it.close)
        self.assertNotIn("transliteration:", wordgen.make(it, "cane", None, {"lang": "it", "gloss": "en"},
                                                          set(), "s")["markdown"])

    def test_the_sentence_line_of_a_dictionary_that_answers_a_word_once(self):
        self.addCleanup(setattr, wordgen, "RULE_LINE_AS_A_BOOK", wordgen.RULE_LINE_AS_A_BOOK)
        wordgen.RULE_LINE_AS_A_BOOK = False         # a0.8.7: the line as a0.8.6 drew it (its own gaps and rules)
        # lookup answers each word once: a word met again reads as before, and a repeated word in the blank
        # is a gap all the same (measured on the owner's Persian corpus: که and ما came out in Persian script)
        old = wordgen.sentence_tokens
        self.addCleanup(setattr, wordgen, "sentence_tokens", old)
        t = "اگر ما صلح نداریم، که ما فراموش کرده ایم."
        sounds = {"اگر": "agar", "ما": "mā", "صلح": "solh", "نداریم،": "nadārim", "که": "ke",
                  "فراموش": "farāmuš", "کرده": "karde", "ایم.": "im"}

        def once(code, text):
            out, at, seen = [], 0, set()
            for w in text.split():
                i = text.find(w, at)
                at = i + len(w)
                if w not in seen:
                    seen.add(w)
                    out.append((i, at, "", sounds.get(w, "")))
            return out
        wordgen.sentence_tokens = once
        self.assertEqual(wordgen.sentence_reading("fa", t)["translit"],
                         "agar mā solh nadārim, ke mā farāmuš karde im.")
        second = t.find("ما", 10)
        self.assertEqual(wordgen.sentence_reading("fa", t, (second, 2))["translit"],
                         "agar mā solh nadārim, ke ___ farāmuš karde im.")
        # fewer than two words in three known: no line at all
        wordgen.sentence_tokens = lambda code, text: [(0, 3, "", "agar")]
        self.assertEqual(wordgen.sentence_reading("fa", t)["translit"], "")

    def test_turkish_dotted_capitals(self):
        c = F.turkish(os.path.join(self.tmp, "tr.db"))
        self.addCleanup(c.close)
        ex = wordgen.make(c, "ılık", None, {"lang": "tr", "gloss": "en"}, set(), "s")
        self.assertEqual(ex["answer"], "Ilık")
        self.assertEqual(ex["accept"], ["ılık"])
        self.assertEqual(errors_of(ex, "tr"), [])
        self.assertEqual(wordgen.judge("tr", ex["accept"], [], "ILIK"), "right")
        # the dotless ı typed as i is spelling, "right, mind the spelling" (a0.8.3, fixes.md 13 fold; a0.8.2 said
        # "wrong" for two of them and "one letter off" for one)
        self.assertEqual(wordgen.judge_detail("tr", ex["accept"], [], "ilik"), {"verdict": "right", "spelling": True})
        self.assertEqual(wordgen.judge_detail("tr", ex["accept"], [], "ılik"), {"verdict": "right", "spelling": True})
        self.assertEqual(wordgen.judge("tr", ex["accept"], [], "ılk"), "typo")
        self.assertEqual(wordgen.judge("tr", ex["accept"], [], "ekmek"), "wrong")
        self.assertEqual(wordgen.judge("tr", ["istanbul"], [], "İSTANBUL"), "right")


class Judge(unittest.TestCase):
    def test_outcomes(self):
        self.assertEqual(wordgen.judge("it", ["cane"], ["cani"], "Cane"), "right")
        self.assertEqual(wordgen.judge("it", ["cane"], ["cani"], "  cane. "), "right")
        self.assertEqual(wordgen.judge("it", ["cane"], ["cani"], "cani"), "near")
        self.assertEqual(wordgen.judge("it", ["cane"], ["cani"], "cnae"), "typo")      # a swap
        self.assertEqual(wordgen.judge("it", ["cane"], ["cani"], "canne"), "typo")     # an insert
        self.assertEqual(wordgen.judge("it", ["cane"], ["cani"], "gatto"), "wrong")
        self.assertEqual(wordgen.judge("it", ["cane"], [], ""), "wrong")
        self.assertEqual(wordgen.judge("it", ["re"], [], "ra"), "wrong")    # too short for a typo
        self.assertEqual(wordgen.judge("it", ["il cane dorme"], [], "Il cane dorme!"), "right")


if __name__ == "__main__":
    unittest.main()
