# SPDX-License-Identifier: GPL-3.0-or-later
"""THE PRACTICE PACK OF THE WORDS DOOR (lib/wordpack.py, docs/words.md): what the builder makes of small corpora in both shapes
(format 1, and format 2 with Tatoeba's numbers and the pivot tables), small dictionaries (with and without the example and
topic tables), an ARASAAC folder, WordNet's tables and a video on the shelf, in a tree of the test's own."""
import analyzer
import books
import corpus
import download
from fn import test
import getanalysis
import getsyn
import json
import lookup
import os
import re
import scene
import sqlite3
import sys
from test_wordpack import CANE, FA, FA_DICT, FILLER_IT, ITALIAN_DICT, OLD_SORTER, PIANO_FLOOR, PIANO_PLAN, APART, SOLOS, FakeAnalyzer, add_tables, make_corpus, make_dict
import types
from unittest.mock import patch
import wordpack
import wordsense

W = scene.LOADED["words-rules"]
Case, on = W.Case, W.on

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))

class Sentences(W.Tree):
    def common_list(self, rows, but=()):
        """A frequency list of every word of `rows` but `but`, in order: those are level 1 under
        the BAND_EDGES the caller patches, and every other word ranks after them."""
        common = []
        for src, _d in rows:
            common += [w for w in corpus.words_of("it", src) if w not in common and w not in but]
        with open(os.path.join(self.dirs["corpus"], "it.freq.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(common) + "\n")
        return len(common)


@test("the pack: senses split by translation with the word as written")
@on(Sentences)
@patch.object(wordpack, "RULE_LEVEL1_LENGTH", False)
def _(t, me):
    me.corpus("it", "en", PIANO_PLAN + PIANO_FLOOR + FILLER_IT)
    c = me.build()
    trans = {r["trans"]: dict(r) for r in c.execute("SELECT * FROM trans WHERE key='piano'")}
    me.look.eq(set(trans), {"plan", "floor"}, trans)
    me.look.eq((trans["plan"]["split"], trans["floor"]["split"]), (1, 1))
    me.look.eq(trans["plan"]["dict_sense"], -1)     # no dictionary: corpus-led
    got = me.sents(c, "piano")
    me.look.eq(len(got), 8)
    for s in got:
        me.look.eq(s["src"][s["at"]:s["at"] + s["len"]], s["form"])
        me.look.eq(s["form"], "piano")
        me.look.has(s["hit"], s["dst"])
        me.look.eq(s["source"], 1)
        me.look.ok(s["ref"].startswith("text:"))       # format 1: no numbers
        me.look.eq(json.loads(s["origin"])["source"], "tatoeba")
        others = json.loads(s["others"])
        me.look.lacks("piano", others)
    floor = [s for s in got if s["trans"] == "floor"]
    me.look.eq(len(floor), 4)
    a = wordpack.about("it", "en")
    me.look.eq(bool(a["has"]["numbers"]), False)
    me.look.eq(a["has"]["senses_by"], "corpus")


@test("the pack: format 2 refs name the tatoeba numbers and authors")
@on(Sentences)
def _(t, me):
    rows = [(s, d, 100 + i, 900 + i, "giulia", "" if i % 2 else "tom")
            for i, (s, d) in enumerate(PIANO_PLAN + FILLER_IT)]
    me.corpus("it", "en", rows, numbers=True)
    c = me.build()
    s = me.sents(c, "piano")[0]
    me.look.ok(re.search(r"^tatoeba:1\d\d-9\d\d$", s["ref"]))
    o = json.loads(s["origin"])
    me.look.eq(o["licence"], "CC BY 2.0 FR")
    me.look.eq(o["tatoeba"][0]["by"], "giulia")
    me.look.eq(o["tatoeba"][0]["lang"], "it")
    me.look.eq(o["tatoeba"][1]["lang"], "en")
    me.look.ok(wordpack.about("it", "en")["has"]["numbers"])


@test("the pack: every human translation of a kept sentence")
@on(Sentences)
def _(t, me):
    # a0.8.0 review, point 12: the full sentence (form 4) is "compared with every known human
    # translation" -- the corpus's other sentences linked to the same gloss sentence travel in the pack
    dst = PIANO_PLAN[0][1]
    other = "Per domani il progetto è molto semplice."
    many = [("Frase numero %d per un altro piano qui." % i, "Too many.") for i in range(wordpack.ALT_MAX + 5)]
    me.corpus("it", "en", PIANO_PLAN + [(other, dst), (PIANO_PLAN[0][0], dst)] + FILLER_IT + many)
    c = me.build()
    alts = [r[0] for r in c.execute("SELECT src FROM alt WHERE dst = ? ORDER BY rowid", (dst,))]
    me.look.eq(alts, [PIANO_PLAN[0][0], other])          # deduplicated, as written
    # a gloss sentence translated once has nothing to add
    me.look.eq(c.execute("SELECT COUNT(*) FROM alt WHERE dst = ?", (PIANO_PLAN[1][1],)).fetchone()[0], 0)
    for (n,) in c.execute("SELECT COUNT(*) FROM alt GROUP BY dst"):
        me.look.ok(n <= wordpack.ALT_MAX)
    me.look.eq(wordpack.about("it", "en")["has"]["alternatives"], c.execute("SELECT COUNT(*) FROM alt").fetchone()[0])


@test("the pack: near duplicates and the cap of five")
@on(Sentences)
@patch.object(wordpack, "RULE_LEVEL1_LENGTH", False)
def _(t, me):
    rows = list(PIANO_PLAN)
    rows.append(("Il nostro piano per domani è molto semplice!", "Our plan for tomorrow is very simple!"))
    rows += [("Il piano numero %s non era buono per noi." % n, "Plan number %s was not good for us." % n)
             for n in ("uno", "due", "tre", "quattro")]
    me.corpus("it", "en", rows + FILLER_IT)
    c = me.build()
    got = me.sents(c, "piano")
    me.look.eq(len([s for s in got if s["trans"] == "plan"]), wordpack.KEEP_PER_SENSE)
    srcs = [s["src"].rstrip(".!") for s in got]
    me.look.eq(len(srcs), len(set(srcs)), srcs)


@test("the pack: the pool holds each sentence once whatever its translations")
@on(Sentences)
def _(t, me):
    # brief 1.1: the corpus holds one row per translation, and one sentence may have many (tu, Lei,
    # voi...).  Its rows, all of one score, filled the word's pool and `choose` kept one of them:
    # en-it's *ever* had 3,960 sentences in the corpus and 2 in the pack
    many = ("Il piano è semplice e lo sappiamo.",)
    copies = [(many[0], "Variant %d: the plan is simple and we know it." % i)
              for i in range(wordpack.POOL + 8)]
    me.corpus("it", "en", copies + PIANO_PLAN + FILLER_IT)
    c = me.build()
    srcs = [s["src"] for s in me.sents(c, "piano")]
    me.look.eq(len(srcs), 5, srcs)
    me.look.has(many[0], srcs)
    me.look.eq(sorted(set(srcs) - set(many)), sorted(x[0] for x in PIANO_PLAN))


@test("the pack: the pool holds each sentence once in the other direction too")
@on(Sentences)
def _(t, me):
    # brief 1.1, "check the other direction too": English learned, one English sentence with many Italian
    # translations (tu, Lei, voi, masculine, feminine), as en-it's "Have you ever climbed Mt. Fuji?"
    many = "Our plan is simple and we know it."
    copies = [(many, "Variante %d: il nostro piano è semplice e lo sappiamo." % i)
              for i in range(wordpack.POOL + 8)]
    plan = [(e, i) for i, e in PIANO_PLAN]
    me.corpus("en", "it", copies + plan + [(e, i) for i, e in FILLER_IT])
    c = me.build("en", "it")
    srcs = [s["src"] for s in me.sents(c, "plan")]
    me.look.eq(len(srcs), 5, srcs)
    me.look.eq(srcs.count(many), 1, srcs)
    me.look.eq(sorted(set(srcs) - {many}), sorted(e for e, _i in plan))


@test("the pack: the pool takes a sentence once and keeps it when it is pushed out")
@on(Sentences)
def _(t, me):
    # push(): a copy of a sentence already in the pool is turned away; one pushed out of the
    # pool may come back
    b = wordpack._Builder.__new__(wordpack._Builder)
    b.why = None
    w = wordpack._Word("piano", "piano")
    with patch.object(wordpack, "POOL", 2):
        b.push(w, (-1.0, 1, 0, 7, "A", "piano", ()))
        b.push(w, (-1.0, 2, 0, 7, "A", "piano", ()))      # the same sentence, translated again
        b.push(w, (-2.0, 3, 0, 7, "B", "piano", ()))
        me.look.eq(sorted(x[4] for x in w.pool), ["A", "B"])
        b.push(w, (-0.5, 4, 0, 7, "C", "piano", ()))      # better: B goes out
        me.look.eq(sorted(x[4] for x in w.pool), ["A", "C"])
        me.look.eq(w.in_pool, {"A", "C"})
        b.push(w, (-3.0, 5, 0, 7, "D", "piano", ()))      # worse than both: never in
        me.look.eq(w.in_pool, {"A", "C"})


@test("the pack: a sentence one word longer is a near duplicate")
@on(Sentences)
def _(t, me):
    # a0.8.0 review: "near-duplicate" caught only the same set of words
    rows = PIANO_PLAN + [("Il nostro piano per domani è davvero semplice.",
                          "Our plan for tomorrow is really simple.")]
    me.corpus("it", "en", rows + FILLER_IT)
    c = me.build()
    srcs = [s["src"] for s in me.sents(c, "piano")]
    me.look.eq(sum(1 for x in srcs if x.startswith("Il nostro piano per domani")), 1, srcs)
    me.look.eq(len(srcs), 4, srcs)


@test("the pack: a sentence whose rarest word it is comes first")
@on(Sentences)
@patch.object(wordpack, "RULE_NO_MEANING_FEW", False)
def _(t, me):
    # a0.8.0 review: the word being taught is the rarest of its sentence where the sentences allow
    a = ("Il gatto vede il topo nel giardino.", "The cat sees the mouse in the garden.")
    b = ("Il gatto dorme nel giardino della nonna.", "The cat sleeps in grandma's garden.")
    me.corpus("it", "en", [a, b] + FILLER_IT)
    common = []
    for src, _d in [a] + FILLER_IT + [b]:
        common += [w for w in corpus.words_of("it", src) if w not in common and w not in ("gatto", "topo")]
    with open(os.path.join(me.dirs["corpus"], "it.freq.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(common + ["gatto", "topo"]) + "\n")
    c = me.build()
    me.look.eq([s["src"] for s in me.sents(c, "gatto")], [b[0], a[0]])
    me.look.eq([s["src"] for s in me.sents(c, "topo")], [a[0]])


@test("the pack: short sentences only to reach three")
@on(Sentences)
@patch.object(wordpack, "RULE_NO_MEANING_FEW", False)
@patch.object(wordpack, "RULE_LEVEL1_LENGTH", False)
def _(t, me):
    rows = [("Il piano è pronto.", "The plan is ready."),
            ("Ecco il piano.", "Here is the plan."),
            ("Un piano molto buono davvero.", "A really good plan."),
            ("Il piano di Marta per domani è molto semplice.", "Marta's plan for tomorrow is very simple.")]
    me.corpus("it", "en", rows + FILLER_IT)
    c = me.build()
    got = me.sents(c, "piano")
    me.look.eq(len(got), 3, [s["src"] for s in got])
    me.look.eq(got[0]["words"], 9)                      # the long one first
    me.look.ok(all(s["words"] >= wordpack.SENT_SHORT_WORDS for s in got))
    me.look.lacks("Ecco il piano.", [s["src"] for s in got])


@test("the pack: a word is taught only in its own band")
@on(Sentences)
@patch.object(wordpack, "RULE_NO_MEANING_FEW", False)
def _(t, me):
    rare = ("Il piano di Tom prevede uno zeppelin argentato.",
            "Tom's plan includes a silver zeppelin.")
    me.corpus("it", "en", PIANO_PLAN + [rare] + FILLER_IT)
    # every word of the corpus but the four of the rare sentence's own is
    # common (level 1); those four rank after, one level each
    common = []
    for s, _d in PIANO_PLAN + FILLER_IT:
        common += [w for w in corpus.words_of("it", s) if w not in common]
    with open(os.path.join(me.dirs["corpus"], "it.freq.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(common) + "\n")
    n = len(common)
    with patch.object(wordpack, "BAND_EDGES", (n, n + 1, n + 2, n + 3, n + 4)):
        c = me.build()
    piano = c.execute("SELECT level FROM word WHERE key='piano'").fetchone()[0]
    zep = c.execute("SELECT level FROM word WHERE key='zeppelin'").fetchone()[0]
    me.look.ok(piano < zep)
    me.look.lacks(rare[0], [s["src"] for s in me.sents(c, "piano")])
    me.look.eq([s["src"] for s in me.sents(c, "zeppelin")], [rare[0]])
    me.look.eq(me.sents(c, "zeppelin")[0]["level"], zep)


@test("the pack: one harder word lets a sentence serve a commoner word glossed")
@on(Sentences)
@OLD_SORTER
def _(t, me):
    # A5: a sentence with ONE word harder than piano's band serves piano, after piano's own-band
    # sentences, and says which word to gloss, where, and with the meaning the pack gives it;
    # two harder words, or one the pack has no meaning for, keep it out as before
    own = PIANO_PLAN[:2]
    one = [("Il piano per lo zeppelin è pronto oggi.", "The plan for the zeppelin is ready today."),
           ("Abbiamo un piano nuovo per lo zeppelin.", "We have a new plan for the zeppelin."),
           ("Lui ha un piano: lo zeppelin parte domani.", "He has a plan: the zeppelin leaves tomorrow.")]
    zep = [("Lo zeppelin vola sopra la città oggi.", "The zeppelin flies over the city today."),
           ("Mio fratello guarda lo zeppelin ogni sera.", "My brother watches the zeppelin every evening."),
           ("Domani lo zeppelin parte alle otto.", "Tomorrow the zeppelin leaves at eight.")]
    two = ("Il piano dello zeppelin argentato è pronto.", "The silver zeppelin's plan is ready.")
    bare = ("Il nostro piano è molto bizzarro oggi.", "Our plan is very odd today.")
    rows = own + one + zep + [two, bare] + FILLER_IT
    me.corpus("it", "en", rows)
    n = me.common_list(rows, but=("zeppelin", "argentato", "bizzarro", "dello"))
    with patch.object(wordpack, "BAND_EDGES", (n, n + 100, n + 200, n + 300, n + 400)):
        c = me.build()
    me.look.eq(c.execute("SELECT level FROM word WHERE key='piano'").fetchone()[0], 1)
    me.look.eq(c.execute("SELECT level FROM word WHERE key='zeppelin'").fetchone()[0], 2)
    got = me.sents(c, "piano")
    srcs = [x["src"] for x in got]
    me.look.eq(sorted(srcs[:2]), sorted(x[0] for x in own))      # its own band's first
    me.look.eq(sorted(srcs[2:]), sorted(x[0] for x in one))
    me.look.lacks(two[0], srcs)                       # two harder words
    me.look.lacks(bare[0], srcs)                      # bizzarro has no meaning in the pack
    me.look.eq([x["help"] for x in got[:2]], ["", ""])
    for x in got[2:]:
        h = json.loads(x["help"])
        me.look.eq(len(h), 1)
        me.look.eq(h[0]["key"], "zeppelin")
        me.look.eq(x["src"][h[0]["at"]:h[0]["at"] + h[0]["len"]], "zeppelin")
        me.look.eq(h[0]["gloss"], "zeppelin")
    me.look.eq(c.execute("SELECT nsent FROM word WHERE key='piano'").fetchone()[0], 5)
    # (every common word of those sentences may take them the same way: the count is the pack's)
    me.look.eq(wordpack.about("it", "en")["has"]["helped"], c.execute("SELECT COUNT(*) FROM sent WHERE help != ''").fetchone()[0])
    # bizzarro (in one sentence: no translation of its own to come) is known for no help before
    # the sentences are chosen, so its sentence takes no place of piano's and none is dropped after
    me.look.eq(wordpack.about("it", "en")["has"]["help_dropped"], 0)
    # zeppelin's own sentences need no help
    me.look.ok(all(x["help"] == "" for x in me.sents(c, "zeppelin")))


@test("the pack: a second harder word only for a word short of three")
@on(Sentences)
@OLD_SORTER
def _(t, me):
    # brief 1.4 (the owner, 2026-12-04): a sentence with two harder words serves a word every other
    # sentence leaves short of three, after them, both words glossed on a tap; a word with three
    # takes none
    own = PIANO_PLAN[:1]
    one = [("Il piano per lo zeppelin è pronto oggi.", "The plan for the zeppelin is ready today.")]
    two = [("Il piano dello zeppelin argentato è pronto.", "The silver zeppelin's plan is ready."),
           ("Abbiamo un piano per lo zeppelin argentato.", "We have a plan for the silver zeppelin.")]
    zep = [("Lo zeppelin vola sopra la città oggi.", "The zeppelin flies over the city today."),
           ("Mio fratello guarda lo zeppelin ogni sera.", "My brother watches the zeppelin every evening."),
           ("Domani lo zeppelin parte alle otto.", "Tomorrow the zeppelin leaves at eight.")]
    arg = [("Il vecchio treno argentato parte domani.", "The old silver train leaves tomorrow."),
           ("Lei ha comprato una macchina argentata ieri.", "She bought a silver car yesterday."),
           ("Mio cugino ha un orologio argentato nuovo.", "My cousin has a new silver watch.")]
    # gatto: three of its own band, and a sentence with two harder words it never needs
    gatto = [("Il gatto dorme sempre sul divano.", "The cat always sleeps on the sofa."),
             ("Mio fratello ha un gatto nero.", "My brother has a black cat."),
             ("La ragazza guarda il gatto in giardino.", "The girl watches the cat in the garden."),
             ("Il gatto guarda lo zeppelin argentato.", "The cat watches the silver zeppelin.")]
    rows = own + one + two + zep + arg + gatto + FILLER_IT
    me.corpus("it", "en", rows)
    n = me.common_list(rows, but=("zeppelin", "argentato", "argentata"))
    with patch.object(wordpack, "BAND_EDGES", (n, n + 100, n + 200, n + 300, n + 400)):
        c = me.build()
    got = me.sents(c, "piano")
    srcs = [x["src"] for x in got]
    me.look.eq(srcs[:2], [own[0][0], one[0][0]], srcs)
    # (with no dictionary a harder word's meaning is a guess until its own translation is read,
    # and a guessed help does not count towards three: both are taken)
    me.look.eq(sorted(srcs[2:]), sorted(x[0] for x in two))
    for x in got[2:]:
        h = json.loads(x["help"])
        me.look.eq(sorted(y["key"] for y in h), ["argentato", "zeppelin"])
        me.look.eq(sorted(y["gloss"] for y in h), ["silver", "zeppelin"], h)
    me.look.eq(sorted(x["src"] for x in me.sents(c, "gatto")), sorted(x[0] for x in gatto[:3]))
    # turned off, piano keeps two
    with patch.object(wordpack, "BAND_EDGES", (n, n + 100, n + 200, n + 300, n + 400)), \
            patch.object(wordpack, "HELP_FALLBACK", 1):
        c = me.build()
    me.look.eq([x["src"] for x in me.sents(c, "piano")], srcs[:2])


@test("the pack: without the allowance a commoner word keeps only its band")
@on(Sentences)
def _(t, me):
    own = PIANO_PLAN[:2]
    one = [("Il piano per lo zeppelin è pronto oggi.", "The plan for the zeppelin is ready today.")]
    rows = own + one + FILLER_IT
    me.corpus("it", "en", rows)
    n = me.common_list(rows, but=("zeppelin",))
    with patch.object(wordpack, "BAND_EDGES", (n, n + 100, n + 200, n + 300, n + 400)), \
            patch.object(wordpack, "HELP_WORDS", 0):
        c = me.build()
    me.look.lacks(one[0][0], [x["src"] for x in me.sents(c, "piano")])


@test("the pack: sentence lengths come from the corpus")
@on(Sentences)
def _(t, me):
    # A4: a corpus whose sentences are long prefers long ones; Italian's 6-15 is not every
    # language's.  Its range is in the pack's meta and about()
    long_ = [("%s %s e poi %s." % (a, b, b2), "%s %s and then %s." % (c_, d, d2))
             for a, c_ in (("Mio cugino", "My cousin"), ("La ragazza", "The girl"),
                           ("Il vecchio", "The old man"), ("Lo studente", "The student"))
             for (b, d), (b2, d2) in zip(
                 (("legge un libro in giardino", "reads a book in the garden"),
                  ("mangia una mela in cucina", "eats an apple in the kitchen"),
                  ("guarda la televisione ogni sera", "watches television every evening")),
                 (("scrive una lettera alla nonna", "writes a letter to grandma"),
                  ("ascolta la musica alla radio", "listens to music on the radio"),
                  ("beve un caffè al bar", "drinks a coffee at the bar")))]
    seventeen = ("Il piano di mio cugino per domani sera è molto semplice ma forse non funziona mai bene.",
                 "My cousin's plan for tomorrow evening is very simple but perhaps never works well.")
    me.look.eq(len(corpus.words_of("it", seventeen[0])), 17)
    rows = PIANO_PLAN + [seventeen] + long_ * 3
    me.corpus("it", "en", rows)
    with patch.object(wordpack, "LENGTH_MIN_PAIRS", 10):
        c = me.build()
    lens = wordpack.about("it", "en")["lengths"]
    me.look.eq(lens["by"], "corpus")
    me.look.ok(lens["max"] >= 17)
    me.look.ok(lens["min"] > wordpack.SENT_MIN_WORDS)
    me.look.has(seventeen[0], [x["src"] for x in me.sents(c, "piano")])
    # a small corpus keeps Italian's own
    me.corpus("it", "en", rows)
    c = me.build()
    me.look.eq(wordpack.about("it", "en")["lengths"]["by"], "default")
    me.look.lacks(seventeen[0], [x["src"] for x in me.sents(c, "piano")])


@test("the pack: lengths from shares")
@on(Sentences)
def _(t, me):
    # Italian-English's own shape gives back its 4, 6-15 (the shares were measured on it)
    it = {1: 5, 2: 43, 3: 122, 4: 190, 5: 210, 6: 171, 7: 114, 8: 64, 9: 35, 10: 18, 11: 10,
          12: 6, 13: 3, 14: 2, 15: 2, 16: 5}
    got = wordpack.lengths_from({k: v * 100 for k, v in it.items()})
    me.look.eq((got["short"], got["min"], got["max"], got["mid"]), (4, 6, 15, [7, 10]))
    # the same sentences said in one word fewer: every cut one lower
    tr = {k - 1: v * 100 for k, v in it.items() if k > 1}
    tr[1] += 500
    got = wordpack.lengths_from(tr)
    me.look.eq((got["short"], got["min"], got["max"]), (3, 5, 15))   # (15: the ceiling's floor)
    # never under the floor, and too few pairs to say anything: Italian's
    me.look.ok(wordpack.lengths_from({1: 900, 2: 900, 3: 200, 4: 100})["short"] >= wordpack.LENGTH_FLOOR)
    me.look.eq(wordpack.lengths_from({8: 100})["by"], "default")


@test("the pack: names written with a capital are not words")
@on(Sentences)
@patch.object(wordpack, "RULE_NO_MEANING_FEW", False)
def _(t, me):
    rows = [("Ieri %s è andato al mercato con sua madre." % "Marco", "Yesterday Marco went to the market with his mother."),
            ("Domani anche Marco viene alla festa da noi.", "Tomorrow Marco is coming to the party too."),
            ("Penso che Marco sia molto stanco stasera.", "I think Marco is very tired tonight."),
            ("Non ho mai visto Marco così felice prima.", "I have never seen Marco so happy before.")]
    me.corpus("it", "en", rows + FILLER_IT)
    c = me.build()
    me.look.eq(c.execute("SELECT 1 FROM word WHERE key='marco'").fetchone(), None)
    me.look.ok(c.execute("SELECT 1 FROM word WHERE key='madre'").fetchone() is not None)


@test("the pack: cancel keeps the pack that was there")
@on(Sentences)
def _(t, me):
    me.corpus("it", "en", PIANO_PLAN + FILLER_IT)
    me.build()
    before = os.path.getsize(wordpack.path_for("it", "en"))
    seen = []
    with me.look.raises(download.Cancelled):
        wordpack.build("it", "en", say=lambda *_a: None,
                       progress=lambda d, t, p: seen.append((d, t, p)), cancel=lambda: True)
    me.look.eq(os.path.getsize(wordpack.path_for("it", "en")), before)
    me.look.eq(bool(os.path.exists(wordpack.path_for("it", "en") + ".part")), False)
    seen = []
    wordpack.build("it", "en", say=lambda *_a: None, progress=lambda d, t, p: seen.append((d, t, p)))
    me.look.eq(seen[-1][0], seen[-1][1])


@test("the pack: about open and bands")
@on(Sentences)
def _(t, me):
    me.look.eq(wordpack.about("it", "en"), {})
    me.look.eq(wordpack.open("it", "en"), None)
    me.corpus("it", "en", PIANO_PLAN + PIANO_FLOOR + FILLER_IT)
    me.build()
    a = wordpack.about("it", "en")
    me.look.eq(a["format"], str(wordpack.PACK_FORMAT))
    me.look.eq(a["lang"], "it")
    me.look.eq(a["corpus_built"], "2026-12-01")
    me.look.eq([b["level"] for b in a["bands"]], list(range(1, 7)))
    b1 = a["bands"][0]
    me.look.ok(b1["words"] > 10)
    me.look.eq(bool(b1["ready"]), False)                 # fewer than BAND_MIN_WORDS words
    # workstream 4 (a thin pair says so) reads these: per level the words and those with 3 sentences or more
    db = sqlite3.connect(wordpack.path_for("it", "en"))
    for b in a["bands"]:
        me.look.eq((b["words"], b["usable"]), db.execute(
            "SELECT COUNT(*), COALESCE(SUM(nsent >= 3), 0) FROM word WHERE level = ?", (b["level"],)).fetchone())
    db.close()
    with patch.object(wordpack, "BAND_MIN_WORDS", 1):
        me.build()
    me.look.ok(wordpack.about("it", "en")["bands"][0]["ready"])


@test("the pack: a frequency list sets the rank")
@on(Sentences)
@patch.object(wordpack, "RULE_NO_MEANING_FEW", False)
def _(t, me):
    me.corpus("it", "en", PIANO_PLAN + FILLER_IT)
    # a list holds the corpus's words, as a real one does (FREQ_COVER: a list of other words is left unused)
    cc = sqlite3.connect(corpus.path_for("it", "en"))
    rest = [w for (w,) in cc.execute("SELECT word FROM df WHERE word != 'macchina' ORDER BY n DESC, word")]
    cc.close()
    with open(os.path.join(me.dirs["corpus"], "it.freq.txt"), "w", encoding="utf-8") as f:
        f.write("macchina\nil\n" + "".join(w + "\n" for w in rest))
    c = me.build()
    me.look.eq(c.execute("SELECT key FROM word WHERE rank = 1").fetchone()[0], "macchina")
    me.look.ok(wordpack.about("it", "en")["has"]["frequency_list"])




class Traced(W.Tree):
    """The measure's hook (TRACE, tests/words_eval): each step that turns a sentence away names itself."""

    def tearDown(self):
        wordpack.TRACE = None
        super().tearDown()


@test("the pack: every turned away sentence is counted under its step")
@on(Traced)
def _(t, me):
    import collections
    rows = list(PIANO_PLAN)
    rows.append(("Il nostro piano per domani è molto semplice!", "Our plan for tomorrow is very simple!"))
    rows.append(("Piano.", "Plan."))                                             # too short
    me.corpus("it", "en", rows + FILLER_IT)
    wordpack.TRACE = collections.defaultdict(collections.Counter)
    me.build()
    why = wordpack.TRACE["piano"]
    me.look.ok(why["length"] >= 1, dict(why))
    me.look.ok((why["near-duplicate"] + why["same sentence again"]) >= 1, dict(why))
    me.look.ok(set(why) <= set(wordpack.STEPS), dict(why))


@test("the pack: nothing is counted without a measure")
@on(Traced)
def _(t, me):
    me.corpus("it", "en", PIANO_PLAN + FILLER_IT)
    me.look.eq(wordpack.TRACE, None)
    me.build()
    me.look.eq(wordpack.TRACE, None)


class WithDictionary(W.Tree):
    def common_list(self, rows, but=()):
        return Sentences.common_list(self, rows, but)


@test("the pack: forms under headwords names and unknown words")
@on(WithDictionary)
def _(t, me):
    me.corpus("it", "en", CANE + FILLER_IT)
    me.dictionary("it", ITALIAN_DICT)
    c = me.build()
    me.look.eq(c.execute("SELECT key FROM form WHERE form='cani'").fetchone()[0], "cane")
    me.look.eq(c.execute("SELECT key FROM form WHERE form='sono'").fetchone()[0], "essere")
    me.look.eq(c.execute("SELECT 1 FROM word WHERE key='tom'").fetchone(), None)
    # a word the dictionary does not know is no word of the pack
    me.look.eq(c.execute("SELECT 1 FROM word WHERE key='divano'").fetchone(), None)
    w = dict(c.execute("SELECT * FROM word WHERE key='cane'").fetchone())
    me.look.eq((w["head"], w["pos"], w["gloss"]), ("cane", "noun", "dog, male dog"))
    e = dict(c.execute("SELECT * FROM word WHERE key='essere'").fetchone())
    me.look.eq(e["gloss"], "to exist")                    # not the usage note
    forms = {s["form"] for s in me.sents(c, "cane")}
    me.look.eq(forms, {"cane", "cani"})
    t = c.execute("SELECT trans, dict_sense FROM trans WHERE key='cane'").fetchall()
    me.look.eq([tuple(x) for x in t], [("dog", 0)])
    # Tom is no harder than anything: a sentence with him still teaches
    me.look.has("Il cane di Tom dorme sempre sul divano.", [s["src"] for s in me.sents(c, "cane")])
    me.look.eq(wordpack.about("it", "en")["has"]["senses_by"], "dictionary+corpus")


@test("the pack: a headword of several words found where it stands together")
@on(WithDictionary)
def _(t, me):
    me.corpus("it", "en", CANE + FILLER_IT)
    me.dictionary("it", ITALIAN_DICT)
    c = me.build()
    w = c.execute("SELECT multi, head FROM word WHERE key='dare via'").fetchone()
    me.look.eq(tuple(w), (1, "dare via"))
    got = me.sents(c, "dare via")
    me.look.eq({s["form"] for s in got}, {"diede via"})
    s = got[0]
    me.look.eq(s["src"][s["at"]:s["at"] + s["len"]], "diede via")
    me.look.lacks("via", json.loads(s["others"]))


@test("the pack: a word's key is the same in every pair of its language")
@on(WithDictionary)
@patch.object(wordpack, "RULE_NO_MEANING_FEW", False)
def _(t, me):
    # the specification, "A stable key, no pair id": a word's key is its folded headword, the same in
    # Italian in English and Italian in French, so its schedule follows it from one pair to the other
    me.corpus("it", "en", CANE + FILLER_IT)
    me.corpus("it", "fr", [(i, "Phrase %d." % n) for n, (i, _e) in enumerate(CANE + FILLER_IT)])
    me.dictionary("it", ITALIAN_DICT)
    en = {tuple(r) for r in me.build("it", "en").execute("SELECT key, head FROM word")}
    fr = {tuple(r) for r in me.build("it", "fr").execute("SELECT key, head FROM word")}
    me.look.ok(en)
    me.look.eq({k for k, _h in en}, {k for k, _h in fr})
    for k, head in en:
        me.look.eq(k, head.lower())
        me.look.eq(bool(any(x in k for x in ("it-en", "it-fr", ":", "#"))), False, k)


@test("the pack: wiktionary examples when the gloss is english")
@on(WithDictionary)
def _(t, me):
    me.corpus("it", "en", PIANO_PLAN + FILLER_IT + CANE[:1])
    ex = [(1, 0, "Il mio cane corre sempre dietro ai gatti.", "My dog always runs after cats.", "Q1"),
          (1, 0, "Cane", "Dog", "")]                                  # too short: not kept
    me.dictionary("it", ITALIAN_DICT, examples=ex, topics=[(1, 0, "mammals")])
    c = me.build()
    got = me.sents(c, "cane")
    me.look.eq([s["source"] for s in got], [1, 2])          # Tatoeba first
    s = got[1]
    me.look.eq((s["source"], s["ref"], s["whole"]), (2, "wiktionary:cane:0:0", 1))
    o = json.loads(s["origin"])
    me.look.eq((o["source"], o["entry"], o["licence"]), ("wiktionary", "cane", "CC BY-SA 4.0"))
    me.look.eq(s["trans"], "dog")
    me.look.has(("mammals", "wiktionary"), [tuple(r) for r in c.execute("SELECT topic, source FROM topic WHERE key='cane'")])
    has = wordpack.about("it", "en")["has"]
    me.look.ok(has["examples"] and has["topics"])


@test("the pack: no examples for another gloss and older dictionaries")
@on(WithDictionary)
@patch.object(wordpack, "RULE_NO_MEANING_FEW", False)
def _(t, me):
    me.corpus("it", "fr", [("Il mio cane corre sempre dietro ai gatti.", "Mon chien court toujours après les chats.")])
    ex = [(1, 0, "Il mio cane dorme sempre sul divano.", "My dog always sleeps on the sofa.", "")]
    me.dictionary("it", ITALIAN_DICT, examples=ex)
    c = me.build("it", "fr")
    me.look.eq([s["source"] for s in me.sents(c, "cane")], [1])
    me.look.eq(c.execute("SELECT gloss FROM word WHERE key='cane'").fetchone()[0], "")
    me.look.eq(wordpack.about("it", "fr")["has"]["senses_by"], "corpus")
    # a0.8.0 review, point 8: the example table is installed, but no example was used
    me.look.eq(wordpack.about("it", "fr")["has"]["used"]["examples"], 0)


@test("the pack: a pivot is kept with its route and its three authors")
@on(WithDictionary)
def _(t, me):
    # cane has no direct pair here, and essere three: what a pivot keeps (its route, the middle and the
    # three authors).  Which word reads pivots (1.2: one short of three, after its own) is held by the
    # test after this one
    piv = [("Il mio cane corre sempre dietro ai gatti.", "My dog always runs after cats.",
            5, 7, "fra", "Mon chien court toujours après les chats.", 6, 2),
           ("Io sono molto stanco dopo il lavoro di ieri.", "I am very tired after yesterday's work.",
            8, 9, "fra", "Je suis très fatigué.", 10, 1)]
    me.corpus("it", "en", PIANO_PLAN + FILLER_IT[:3] + CANE[-1:], pivots=piv)
    me.dictionary("it", ITALIAN_DICT)
    c = me.build()
    got = me.sents(c, "cane")
    me.look.eq(len(got), 1)
    s = got[0]
    me.look.eq((s["source"], s["whole"], s["ref"]), (4, 0, "pivot:5-6-7"))
    o = json.loads(s["origin"])
    me.look.eq((o["via"], o["routes"]), ("fra", 2))
    me.look.eq([x["lang"] for x in o["tatoeba"]], ["it", "fra", "en"])
    # a0.8.0 review, point 7: the middle sentence is credited to its author too
    me.look.eq([x["by"] for x in o["tatoeba"]], ["ann", "carla", "bob"])
    # essere has three direct pairs: it reads no pivot (1.2), so its pivot is not taken
    me.look.ok(len(me.sents(c, "essere")) >= 3)
    me.look.eq({s["source"] for s in me.sents(c, "essere")}, {1})
    me.look.ok(wordpack.about("it", "en")["has"]["pivots"])
    me.look.eq(wordpack.about("it", "en")["has"]["used"]["pivots"], 1)


@test("the pack: pivots for a word short of three after its direct pairs")
@on(WithDictionary)
@patch.object(wordpack, "RULE_LEVEL1_LENGTH", False)
def _(t, me):
    # brief 1.2: pivoted pairs were read only for a word with no sentence at all (Persian used 970
    # of its corpus's 6,973).  Now a word the direct pairs leave short of three reads them, after
    # its own; one with three needs none; a pivot may hold the one harder word a direct pair may,
    # glossed on a tap
    direct = [CANE[0], CANE[2]]
    zep = [("Lo zeppelin vola sopra la città oggi.", "The zeppelin flies over the city today."),
           ("Mio fratello guarda lo zeppelin ogni sera.", "My brother watches the zeppelin every evening."),
           ("Domani lo zeppelin parte alle otto.", "Tomorrow the zeppelin leaves at eight.")]
    piv = [("Il mio cane corre sempre dietro ai gatti.", "My dog always runs after cats.",
            5, 7, "fra", "Mon chien court toujours après les chats.", 6, 2),
           ("Il cane guarda lo zeppelin dalla finestra.", "The dog watches the zeppelin from the window.",
            8, 9, "fra", "Le chien regarde le zeppelin.", 10, 1),
           ("Il nostro piano per la festa è pronto.", "Our plan for the party is ready.",
            11, 12, "fra", "Notre plan pour la fête est prêt.", 13, 1)]
    rows = direct + PIANO_PLAN + zep + FILLER_IT
    me.corpus("it", "en", rows, pivots=piv)
    n = me.common_list(rows + [p[:2] for p in piv], but=("zeppelin",))
    with patch.object(wordpack, "BAND_EDGES", (n, n + 100, n + 200, n + 300, n + 400)):
        c = me.build()
    me.look.eq(c.execute("SELECT level FROM word WHERE key='zeppelin'").fetchone()[0], 2)
    got = me.sents(c, "cane")
    me.look.eq([x["source"] for x in got], [1, 1, 4, 4], [x["src"] for x in got])
    me.look.eq(sorted(x["src"] for x in got[:2]), sorted(x[0] for x in direct))
    helped = [x for x in got if x["help"]]
    me.look.eq([x["src"] for x in helped], [piv[1][0]])
    h = json.loads(helped[0]["help"])
    me.look.eq([x["key"] for x in h], ["zeppelin"])
    me.look.ok(h[0]["gloss"])
    me.look.eq(helped[0]["level"], 1)
    # piano has four direct pairs: its pivot is not read
    me.look.eq({x["source"] for x in me.sents(c, "piano")}, {1})


@test("the pack: a pivot table without the middle's author still builds")
@on(WithDictionary)
def _(t, me):
    # a corpus fetched before the middle's author was kept: never re-fetched behind the
    # learner's back; the middle is "author not known" (None), not "nobody named" ('')
    piv = [("Il mio cane corre sempre dietro ai gatti.", "My dog always runs after cats.",
            5, 7, "fra", "Mon chien court toujours après les chats.", 6, 2)]
    me.corpus("it", "en", PIANO_PLAN + FILLER_IT[:3], pivots=piv, mid_by=False)
    me.dictionary("it", ITALIAN_DICT)
    c = me.build()
    o = json.loads(me.sents(c, "cane")[0]["origin"])
    me.look.eq([x["by"] for x in o["tatoeba"]], ["ann", None, "bob"])


class Trust(W.Tree):
    """The checks that keep a wrong translation out (2026-12-03, measured on the owner's
    Italian-English: docs/words.md "Translations the pack does not trust")."""


@test("the pack: articles and grammatical prepositions are left out")
@on(Trust)
@OLD_SORTER
def _(t, me):
    rows = [("Il libro di Tom è senza copertina.", "Tom's book is without a cover."),
            ("Il gatto di Maria dorme senza paura.", "Maria's cat sleeps without fear."),
            ("Vado a casa di Luca senza ombrello.", "I go to Luca's house without an umbrella."),
            ("Il cane è sotto il tavolo di legno.", "The dog is under the wooden table."),
            ("La chiave è sotto il libro di Tom.", "The key is under Tom's book."),
            ("Il gatto dorme sotto il letto.", "The cat sleeps under the bed.")] + FILLER_IT
    me.corpus("it", "en", rows)
    me.dictionary("it", ITALIAN_DICT + [
        (20, "il", "article", "the", ["la", "lo"]), (21, "di", "prep", "of", []),
        (22, "senza", "prep", "without", []), (23, "sotto", "prep", "under, below", []),
        (24, "a", "prep", "to, at", []), (25, "a", "noun", "The name of the Latin script letter A/a.", [])])
    # in a fixture this small every word is among the commonest hundred, where a preposition
    # stays only on a content word's sense (GRAMMAR_RANK): the rank rule is off here, the rest on
    with patch.object(wordpack, "GRAMMAR_RANK", 0):
        c = me.build()
    # an article always goes; a preposition stays where its own line names the small word its sentences say
    # (the function-words brief, second round: the owner's aim reverses 2026-12-03 for these): a "to"
    me.look.eq(c.execute("SELECT 1 FROM word WHERE key='il'").fetchone(), None)
    got = [r[0] for r in c.execute("SELECT shown FROM trans WHERE key='a'")]
    me.look.eq(got[:1], ["to"], got)
    for k, t in (("senza", "without"), ("sotto", "under")):
        me.look.eq(c.execute("SELECT shown FROM trans WHERE key=?", (k,)).fetchone()[0], t)


@test("the pack: a marked sense no sentence uses is no gloss")
@on(Trust)
@patch.object(wordpack, "RULE_NO_MEANING_FEW", False)
def _(t, me):
    rows = [("Gli zucchini sono verdi.", "Courgettes are green."),
            ("Mangio gli zucchini ogni giorno.", "I eat courgettes every day.")] + FILLER_IT + CANE
    me.corpus("it", "en", rows)
    e = ITALIAN_DICT + [(30, "zucchino", "noun", "German-speaking Swiss", ["zucchini"])]
    me.dictionary("it", e)
    import sqlite3
    d = sqlite3.connect(lookup.path_for("it"))
    d.execute("UPDATE entry SET sense_tags='Switzerland, colloquial, masculine' WHERE id=30")
    d.commit()
    d.close()
    c = me.build()
    row = c.execute("SELECT gloss FROM word WHERE key='zucchino'").fetchone()
    # the word stays (two sentences of its own), with no gloss: not the Swiss sense no sentence uses
    me.look.ok(row is not None)
    me.look.eq(row[0], "")
    me.look.eq([k for (k,) in c.execute("SELECT key FROM form WHERE form = 'zucchini'")], ["zucchino"])


@test("the pack: an expression of the dictionary owns its translation")
@on(Trust)
def _(t, me):
    # orologeria was taught as `time`: its sentences say "bomba a orologeria", a time bomb
    rows = [("C'è una bomba a orologeria nel treno.", "There's a time bomb on the train."),
            ("La polizia ha trovato una bomba a orologeria.", "The police found a time bomb."),
            ("Era una bomba a orologeria pronta a esplodere.", "It was a time bomb ready to explode."),
            ("Ho passato molto tempo in quella orologeria.", "I spent a lot of time in that watchmaker's.")]
    me.corpus("it", "en", rows + FILLER_IT + CANE)
    me.dictionary("it", ITALIAN_DICT + [
        (50, "orologeria", "noun", "watchmaking\nwatchmaker's (shop or workshop)", []),
        (51, "bomba", "noun", "bomb", []),
        (52, "bomba a orologeria", "noun", "time bomb", [])])
    c = me.build()
    got = [r[0] for r in c.execute("SELECT shown FROM trans WHERE key='orologeria'")]
    me.look.lacks("time", got)
    # shown as the dictionary writes it, bracket kept (two lines): the meanings brief's D (a0.8.5)
    me.look.has("watchmaker's (shop or workshop)", got)


@test("the pack: a compound has its base words' meaning")
@on(Trust)
def _(t, me):
    rows = [("Voglio chiamarla domani mattina.", "I want to call her tomorrow morning."),
            ("Devo chiamarla subito.", "I have to call her right away."),
            ("Puoi chiamarla stasera?", "Can you call her tonight?")] + FILLER_IT + CANE
    me.corpus("it", "en", rows)
    me.dictionary("it", ITALIAN_DICT + [
        (40, "chiamare", "verb", "to call", []),
        (41, "chiamarla", "verb", "compound of the infinitive chiamare with la", [])])
    c = me.build()
    me.look.eq(c.execute("SELECT gloss FROM word WHERE key='chiamarla'").fetchone()[0], "to call")
    me.look.eq(c.execute("SELECT shown FROM trans WHERE key='chiamarla'").fetchone()[0], "call")


class Aligned(W.Tree):
    """Word alignment (lib/wordalign.py): a word's translations come from the words of the
    translation aligned to it, not from everything the translation holds.  A fixture is far
    below ALIGN_MIN_PAIRS, so the threshold is lowered here; each test fails with it raised."""

    def build_aligned(self, on=True):
        # in a fixture this small every word is among the commonest hundred, whose own senses
        # sense_keys() leaves to their sentences (EXPLAIN_RANK): that rule is off here
        with patch.object(wordpack, "ALIGN_MIN_PAIRS", 0 if on else 10 ** 9), \
                patch.object(wordpack, "ALIGN_MIN_FREE_MB", 0), patch.object(wordpack, "EXPLAIN_RANK", 0):
            c = self.build()
        self.look.eq(bool(wordpack.about("it", "en")["has"]["aligned"]), on)
        return c

    def trans(self, c, key):
        return [r[0] for r in c.execute("SELECT shown FROM trans WHERE key=? ORDER BY rowid", (key,))]


@test("the pack: a neighbour's word is not the word's translation")
@on(Aligned)
@OLD_SORTER
def _(t, me):
    # novello's sentences are all about the beach, and none says the dictionary's "newly
    # made": `young` is novello's, `beach` spiaggia's
    rows = [("Il vino novello sulla spiaggia è buono.", "The young wine on the beach is good."),
            ("Bevo vino novello in spiaggia.", "I drink young wine at the beach."),
            ("Sulla spiaggia c'è vino novello.", "There is young wine on the beach."),
            ("Un vino novello e una spiaggia.", "A young wine and a beach.")]
    rows += [("La spiaggia è %s." % a, "The beach is %s." % b) for a, b in (
        ("bella", "beautiful"), ("grande", "big"), ("vuota", "empty"), ("calda", "hot"),
        ("piena", "full"), ("lontana", "far"))]
    rows += [("Il vino è %s." % a, "The wine is %s." % b) for a, b in (
        ("rosso", "red"), ("buono", "good"), ("caro", "expensive"), ("dolce", "sweet"))]
    me.corpus("it", "en", rows + FILLER_IT + CANE)
    # spiaggia is in no dictionary here: no other rule can give `beach` to it
    me.dictionary("it", ITALIAN_DICT + [(60, "novello", "adj", "newly made", []),
                                          (62, "vino", "noun", "wine", [])])
    got = me.trans(me.build_aligned(), "novello")
    me.look.has("young", got)
    me.look.lacks("beach", got)


@test("the pack: a translation of two words is kept whole")
@on(Aligned)
@patch.object(wordpack, "GLOSS_LEAD_RANK", 0)
@OLD_SORTER
def _(t, me):
    # cognome is "last name" in its sentences, which no sense of it writes
    rows = [("Qual è il tuo cognome?", "What is your last name?"),
            ("Il mio cognome è Rossi.", "My last name is Rossi."),
            ("Non so il suo cognome.", "I don't know his last name."),
            ("Scrivi qui il cognome.", "Write your last name here."),
            ("Il cognome di Tom è lungo.", "Tom's last name is long.")]
    rows += [("Nome %s." % n, "Name %s." % n) for n in ("Anna", "Luca", "Marco", "Sara", "Paolo", "Giulia")]
    rows += [("Ultimo %s." % a, "Last %s." % b) for a, b in (
        ("treno", "train"), ("giorno", "day"), ("libro", "book"), ("pezzo", "piece"))]
    me.corpus("it", "en", rows + FILLER_IT + CANE)
    me.dictionary("it", ITALIAN_DICT + [(70, "cognome", "noun", "surname", []),
                                          (71, "nome", "noun", "name", []),
                                          (72, "ultimo", "adj", "last", [])])
    me.look.eq(me.trans(me.build_aligned(), "cognome")[:1], ["last name"])


@test("the pack: a form another word also has gives that word's meaning away")
@on(Aligned)
def _(t, me):
    # "chiese" is churches and chiedere's "asked": chiesa is `church`, never `asked`
    rows = [("Tom chiese a Maria di venire.", "Tom asked Maria to come."),
            ("Lei chiese un caffè.", "She asked for a coffee."),
            ("Mi chiese dove fosse.", "He asked me where it was."),
            ("Gli chiese aiuto.", "She asked him for help."),
            ("La chiesa è vecchia.", "The church is old."),
            ("Andiamo in chiesa domenica.", "We go to church on Sunday."),
            ("Le chiese di Roma sono belle.", "The churches of Rome are beautiful.")]
    me.corpus("it", "en", rows + FILLER_IT + CANE)
    me.dictionary("it", ITALIAN_DICT + [(80, "chiesa", "noun", "church", ["chiese"]),
                                          (81, "chiedere", "verb", "to ask", ["chiese", "chiesto"])])
    got = me.trans(me.build_aligned(), "chiesa")
    me.look.has("church", got)
    me.look.lacks("asked", got)


class ArabicStandIn(FakeAnalyzer):
    """A stand-in for Farahidi: each word of `vowelled` {surface: [(vocalized, stem, upos, clitics)]} gets those
    candidates, chosen by the sentence (CONTEXTUAL); every other word nothing."""
    name = "farahidi"

    def __init__(self, vowelled):
        super().__init__(("ar",), {})
        self.vowelled = vowelled

    def analyze(self, code, text, syntax=False, context=""):
        tokens = []
        for i, (a, b) in enumerate(analyzer.source_tokens(text)):
            surface = text[a:b]
            cands = tuple(analyzer.Candidate(source="farahidi", rank=n, lemma=st, vocalized=v, stem=st, upos=u,
                                             clitics=tuple({"kind": k, "form": f} for k, f in cl))
                          for n, (v, st, u, cl) in enumerate(self.vowelled.get(surface, ())))
            sel = analyzer.Selection(source="farahidi", lemma=cands[0].lemma,
                                     lemma_status=analyzer.CONTEXTUAL) if cands else None
            tokens.append(analyzer.Token(id="t%d" % i, start=a, end=b, surface=surface, sentence="s0",
                                         candidates=cands, selection=sel))
        return analyzer.Result(language=code, text=text, outcome=analyzer.OK, backend="farahidi",
                               sentences=(("s0", 0, len(text)),), tokens=tuple(tokens))


class PersianSyntaxStandIn(FakeAnalyzer):
    """A stand-in for UDPipe's Persian parse with dependencies: خوب and بزرگ are adjectives (amod) of the word
    before them, کتاب and میز nouns, روی an adposition (case) of the word after it; every other word hangs on the
    last word of the sentence."""

    ADJ, NOUN = {"خوب", "بزرگ"}, {"کتاب", "میز", "اتاق", "کتابخانه"}

    def __init__(self):
        super().__init__(("fa",), {})

    def analyze(self, code, text, syntax=False, context=""):
        spans = analyzer.source_tokens(text)
        last = len(spans)
        tokens = []
        for i, (a, b) in enumerate(spans):
            surface = text[a:b]
            if not syntax:
                head = rel = None
            elif surface in self.ADJ:
                head, rel = "s0.w%d" % i, "amod"
            elif surface == "روی":
                head, rel = "s0.w%d" % (i + 2), "case"
            elif i + 1 == last:
                head, rel = None, "root"
            else:
                head, rel = "s0.w%d" % last, "dep"
            upos = "ADJ" if surface in self.ADJ else "NOUN" if surface in self.NOUN else \
                "PUNCT" if not surface.strip(".") else "X"
            word = analyzer.Word(id="s0.w%d" % (i + 1), token="t%d" % i, source="udpipe",
                                 status=analyzer.CONTEXTUAL, lemma=surface, upos=upos, start=a, end=b,
                                 surface=surface, head=head, relation=rel)
            tokens.append(analyzer.Token(id="t%d" % i, start=a, end=b, surface=surface, sentence="s0",
                                         words=(word,)))
        return analyzer.Result(language=code, text=text, outcome=analyzer.OK, backend="udpipe",
                               sentences=(("s0", 0, len(text)),), tokens=tuple(tokens))


class NoAnalyzer(W.Tree):
    """The after-second-evaluation brief, workstream 1, as the owner's answers of 2026-12-11 changed it
    (TODOs/PROMPT-a0.8.3-words-readings-and-other-answers.md §3.3), and the function-words brief (a0.8.5): the
    analyzer only says which of a word's entries a sentence uses -- the reading of the words the transliteration line
    leaves unread, the line's choices, and the role a word is read in (`role`, kept where the reading agreed with the
    pack's filing).  A pack built where one is installed has the same rows in every table as the pack built where none
    is, but those three (`reading`, `choice`, `role`) and the line of `has` that says the analyzer was used; for a
    language the analyzer does not read the line of, the reading too; the builder never imports it there."""

    # the fixtures the analyzer used to act on: a form two headwords share (chiese), a word that is its
    # own headword (soldi), a noun and an adverb (piano), a sentence with no translation whose form is shared
    IT_ROWS = [("Tom chiese a Maria di venire.", "Tom asked Maria to come."),
               ("Lei chiese un caffè.", "She asked for a coffee."),
               ("Mi chiese dove fosse.", "He asked me where it was."),
               ("La chiesa è vecchia.", "The church is old."),
               ("Le chiese di Roma sono belle.", "The churches of Rome are beautiful."),
               ("Non ho soldi oggi.", "I have no money today."),
               ("I soldi sono sul tavolo.", "The money is on the table."),
               ("Tom ha bisogno di soldi.", "Tom needs money."),
               ("Parla piano del piano nuovo.", "He talks slowly about the new plan."),
               ("Il piano è semplice.", "The plan is simple."),
               ("Cammina piano, per favore.", "Walk slowly, please.")]

    IT_DICT = [(80, "chiesa", "noun", "church", ["chiese"]), (81, "chiedere", "verb", "to ask", ["chiese"]),
               (82, "soldi", "noun", "money", []), (83, "soldo", "noun", "penny, coin", ["soldi"]),
               (90, "piano", "noun", "plan", ["piani"]), (91, "piano", "adv", "slowly, softly", []),
               (100, "il", "article", "the", ["la", "lo", "le", "i"]), (101, "molto", "adv", "very", []),
               (102, "vecchio", "adj", "old", ["vecchia", "vecchie"])]

    IT_SOLOS = [("Le chiese sono molto vecchie.", 7008, "lucia", 5),
                ("Il forno della nonna è vecchio.", 7001, "lucia", 5)]

    IT_RULES = {"chiese": lambda prev: ("chiesa", "NOUN") if prev.lower() == "le" else ("chiedere", "VERB"),
                "soldi": lambda _p: ("soldo", "NOUN"),
                "piano": lambda prev: ("piano", "ADV") if prev.lower() in ("parla", "cammina") else ("piano", "NOUN")}

    def tables(self, code, gloss="en"):
        """Every row of every table of the pack, in the order it is stored (the day it was built aside)."""
        c = wordpack.open(code, gloss)
        try:
            out = {}
            for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"):
                out[t] = [tuple(r) for r in c.execute('SELECT * FROM "%s" ORDER BY rowid' % t)]
            out["meta"] = [r for r in out["meta"] if r[0] != "built"]
            return out
        finally:
            c.close()

    @staticmethod
    def meta_but_the_analyzer(meta):
        """`meta` without what says the analyzer was used: `has`'s "roles" and the counts of them."""
        out = []
        for k, v in meta:
            try:
                x = json.loads(v)
            except (TypeError, ValueError):
                x = None
            if isinstance(x, dict):
                x = {a: b for a, b in x.items() if a != "roles" and not str(a).startswith("roles:")}
                if k == "line_words":
                    x.pop("gaps", None)    # a0.8.5 (A7): the words the line cannot read, fewer with the analyzer's
                v = json.dumps(x, sort_keys=True)
            out.append((k, v))
        return out

    def same_with_and_without(self, code, rules, keys, backend=None, other=()):
        """Build the pack with no analyzer, then with one made available for `code`: every table equal but
        `reading`, `choice` (a0.8.5: the transliteration line's choices by the sentence, the analyzer's work, empty
        without it) and the tables named in `other` -> (`reading`'s rows without, its rows with)."""
        self.analyzer_put_back_after()
        analyzer.reset(())
        with patch.object(wordpack, "EXPLAIN_RANK", 0):
            self.build(code, "en")
            without = self.tables(code)
            analyzer.reset([backend or FakeAnalyzer((code,), rules)])
            self.look.ok(analyzer.available(code))
            self.build(code, "en")
            with_one = self.tables(code)
        held = {r[0] for r in without["word"]}
        self.look.ok(set(keys) <= held, (keys, sorted(held)))
        self.look.ok(without["sent"])
        self.look.eq(sorted(without), sorted(with_one))
        for t in sorted(without):
            if t not in ("reading", "choice", "role", "meta") and t not in other:
                self.look.eq(without[t], with_one[t], "table %s differs" % t)
        self.look.eq(self.meta_but_the_analyzer(without["meta"]), self.meta_but_the_analyzer(with_one["meta"]))
        self.look.has("roles", json.loads(dict(with_one["meta"])["has"]))
        self.look.lacks("roles", json.loads(dict(without["meta"])["has"]))
        self.look.eq(without["choice"], [])
        self.look.eq(without["role"], [])
        self.look.lacks("analysis", json.loads(dict(without["meta"])["has"]))
        self.tables_with = with_one
        self.tables_without = without
        return without["reading"], with_one["reading"]

    AR_ROWS = [("هذا الكتاب جديد.", "This book is new."), ("قرأت الكتاب أمس.", "I read the book yesterday."),
               ("الكتاب على الطاولة.", "The book is on the table.")] + [
        ("قرأ الولد الكتاب رقم %s." % n, "The boy read book number %s." % n)
        for n in ("واحد", "اثنان", "ثلاثة", "أربعة", "خمسة", "ستة", "سبعة", "ثمانية", "تسعة", "عشرة")]


@test("the pack: the stand in leaves the analyzer as it was")
@on(NoAnalyzer)
def _(t, me):
    # as it was before the test: the Tree's own pin (no analyzer) is put back by the same cleanups
    me.analyzer_put_back_after()
    analyzer.reset([FakeAnalyzer(("it",), {})])
    me.over()
    me.look.eq((dict(analyzer._BACKENDS), analyzer._defaults_loaded), me.analyzer_before)


@test("the pack: an italian pack is the same with an analyzer installed")
@on(NoAnalyzer)
def _(t, me):
    me.corpus("it", "en", me.IT_ROWS + FILLER_IT + CANE, solos=me.IT_SOLOS)
    me.dictionary("it", ITALIAN_DICT + me.IT_DICT)
    me.look.eq(me.same_with_and_without("it", me.IT_RULES, ("chiesa", "soldi", "piano")), ([], []))


@test("the pack: an arabic pack differs only by the analyzer's readings")
@on(NoAnalyzer)
def _(t, me):
    # the owner's decision of 2026-12-11: the analyzer reads the words the line leaves unread, and nothing else
    # of the pack changes.  Here the dictionary gives no sound at all, so every word is unread; the stand-in
    # reads الكتاب (al-kitāb, without its case ending) and the article's sun letter of الطاولة
    me.dictionary("en", [(2, "book", "noun", "A collection of sheets.", [])])
    me.corpus("ar", "en", me.AR_ROWS)
    me.dictionary("ar", [(2, "كتاب", "noun", "book", ["الكتاب"]), (3, "ولد", "noun", "boy", ["الولد"])])
    art = (("proclitic", "ال"),)
    stand_in = ArabicStandIn({"الكتاب": [("الْكِتَابُ", "كِتَاب", "NOUN", art), ("الْكِتَابَ", "كِتَاب", "NOUN", art)],
                              "الطاولة": [("الطَّاوِلَةِ", "طَاوِلَة", "NOUN", art)]})
    without, with_one = me.same_with_and_without("ar", {}, ("كتاب",), stand_in)
    me.look.ok(without)
    me.look.eq([r[:3] for r in without], [r[:3] for r in with_one])       # the same words, unread
    me.look.eq({r[3] for r in without}, {""})
    import wordgen
    srcs = {wordgen.sentence_hash(a): a for a, _b in me.AR_ROWS}
    read = {(srcs[r[0]][r[1]:r[1] + r[2]], r[3]) for r in with_one if r[3]}
    me.look.has(("الكتاب", "al-kitāb"), read)
    me.look.ok(read <= ({("الكتاب", "al-kitāb"), ("الطاولة", "aṭ-ṭāwila")}))


@test("the pack: a persian pack is the same with an analyzer installed")
@on(NoAnalyzer)
def _(t, me):
    # UDPipe reads no Persian sound the table of affix sounds does not (lib/wordsound.py): not asked at all
    me.corpus("fa", "en", FA + [("او دیروز کار را کرد.", "He did the work yesterday.")] * 3)
    me.dictionary("fa", FA_DICT)
    without, with_one = me.same_with_and_without("fa", {}, ("پدر",))
    me.look.ok(without)
    me.look.eq(without, with_one)


@test("the pack: a persian pack keeps the parse's ezafe")
@on(NoAnalyzer)
def _(t, me):
    # a0.8.4 (TODOs/PROMPT-a0.8.4-words-persian-ezafe.md, B): where the Persian analyzer is installed, the builder
    # parses each sentence and keeps where a word takes the ezafe (`ezafe`: the sentence's hash, the end of the
    # word); nothing else of the pack changes, and a pack built without the analyzer has the table, empty
    me.corpus("fa", "en", FA + [("او دیروز کار را کرد.", "He did the work yesterday.")] * 3)
    me.dictionary("fa", FA_DICT)
    _r0, _r1 = me.same_with_and_without("fa", {}, ("کتاب",), PersianSyntaxStandIn(), other=("ezafe",))
    me.look.eq(me.tables_without["ezafe"], [])
    import wordgen
    srcs = {wordgen.sentence_hash(a): a for a, _b in FA}
    got = sorted((srcs[h][:at].split()[-1], srcs[h]) for h, at in me.tables_with["ezafe"])
    me.look.eq(got, sorted([("کتاب", "دیروز در کتابخانه یک کتاب خوب خواندم."),
                                  ("میز", "کتاب‌ها روی میز بزرگ اتاق هستند.")]))
    old = wordgen.RULE_TRANSLIT_EZAFE_PARSED
    me.after(setattr, wordgen, "RULE_TRANSLIT_EZAFE_PARSED", old)
    wordgen.RULE_TRANSLIT_EZAFE_PARSED = False
    with patch.object(wordpack, "EXPLAIN_RANK", 0):
        me.build("fa", "en")
    me.look.eq(me.tables("fa")["ezafe"], [])


@test("the pack: a german pack is the same with an analyzer installed")
@on(NoAnalyzer)
def _(t, me):
    # 2.2's noun split from a verb form: a sentence's first Macht went by the analyzer's part of speech
    me.corpus("de", "en", WhichWord.DE_MACHT + [("Macht verdirbt den Charakter.", "It corrupts character.")]
                + [("Er macht das jeden Tag.", "He does that every day.")])
    me.dictionary("de", WhichWord.DE_DICT)
    me.same_with_and_without("de", {
        "macht": lambda prev: ("machen", "VERB") if prev.lower() in ("er", "sie", "was", "das")
        else ("Macht", "NOUN")}, ("machen", "macht"))


@test("the pack: a catalan pack is the same with an analyzer installed")
@on(NoAnalyzer)
def _(t, me):
    # a regrouped form (soc under ser) whose one stump sentence the analyzer used to give back
    more = [("Sempre soc puntual a la feina.", "I am always on time at work."),
            ("Aquí soc el cap de la colla.", "Here I am the head of the group."),
            ("Ja soc gran per jugar.", "I am already old to play."),
            ("Avui no soc al despatx.", "Today I am not at the office."),
            ("Vaig seure al soc del jardí.", "I sat on the garden stump."),
            ("Els socs del bosc són vells.", "The forest stumps are old."),
            ("Hi ha socs per tot arreu.", "There are stumps everywhere."),
            ("Vam cremar els socs secs.", "We burned the dry stumps.")]
    me.corpus("ca", "en", WhichWord.CA_SOC + more + WhichWord.CA_FILL * 2)
    me.dictionary("ca", WhichWord.CA_DICT)
    me.same_with_and_without("ca", {
        "soc": lambda prev: ("soc", "NOUN") if prev.lower() == "al" else ("ser", "AUX"),
        "socs": lambda _p: ("soc", "NOUN")}, ("soc", "ser"))


@test("the pack: the analyzer's step and has analysis are gone from the list the pages and the docs")
@on(NoAnalyzer)
def _(t, me):
    # S1 W1: "has.analysis leaves the pack and every page and document line that reads it. The lost step
    # `analyzer: another word's` leaves the list."  The list itself, then what reads a pack's `has`
    me.look.eq(bool([s for s in wordpack.STEPS if "analy" in s.lower()]), False, wordpack.STEPS)
    reads = re.compile(r"""has\s*(?:\.\s*analysis\b|\[\s*["']analysis["']\s*\])|["']analysis["']\s*:""")
    for rel in ("lib/wordpack.py", "lib/wordgen.py", "lib/words.js", "lib/wordspage.py", "lib/wordjobs.py",
                "docs/words.md"):
        with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
            text = fh.read()
        me.look.eq(bool(reads.findall(text)), False, rel)
        me.look.lacks("analyzer: another word", text, rel)


@test("the pack: with no analyzer installed the builder never imports one")
@on(NoAnalyzer)
def _(t, me):
    import ast
    # driven: whole builds, with the analyzer put out of Python's memory (the stand-in's test has read it),
    # of the three languages whose builds read an analyzer before: Italian with a dictionary and a sentence
    # nobody translated, Persian (its joins and contested forms) and German (the case split).  The
    # analyzer is never loaded.  NO ANALYZER INSTALLED, whatever this computer has (a0.8.7, the tests reworked): its
    # folder (lib/getanalysis.py FOLDER, which the builder reads to know whether one may be there) is an empty one;
    # since a0.8.5 a build where one is installed loads it for the readings, the choices and the roles
    me.corpus("it", "en", me.IT_ROWS + FILLER_IT + CANE, solos=me.IT_SOLOS)
    me.dictionary("it", ITALIAN_DICT + me.IT_DICT)
    me.corpus("fa", "en", FA + [("او دیروز کار را کرد.", "He did the work yesterday.")] * 3)
    me.dictionary("fa", FA_DICT)
    me.corpus("de", "en", WhichWord.DE_MACHT)
    me.dictionary("de", WhichWord.DE_DICT)
    # a stand-in for lib/getanalysis.py, which itself imports the analyzer: its FOLDER alone, empty, as the builder reads
    # it; a build that asked it anything else would end in an error here
    ga = types.ModuleType("getanalysis")
    ga.FOLDER = os.path.join(me.tmp, "analysis")
    os.makedirs(ga.FOLDER)
    with patch.dict(sys.modules, {"getanalysis": ga}):
        for m in [m for m in sys.modules if m.startswith("analy")]:
            del sys.modules[m]
        for code in ("it", "fa", "de"):
            wordpack.build(code, "en", say=lambda *_a: None)
        got = [m for m in sys.modules if m.startswith("analy")]
    for code in ("it", "fa", "de"):
        me.look.ok(os.path.isfile(wordpack.path_for(code, "en")), code)
    me.look.eq(got, [], "imported by a build")
    # and read: no module the build runs names it, not even in a branch the fixtures do not reach -- but where the
    # owner's answers of 2026-12-11 let it in: the readings of the line's unread words (wordpack's `readings`,
    # which asks only a language whose analyzer reads the line, and lib/wordsound.py's reading of an answer)
    # (a0.8.4: and the Persian ezafe's parse, wordpack's `ezafes`, which imports it only where it may be there)
    # (a0.8.5: and the transliteration line's choices by the sentence, wordpack's `choices`, the same way)
    # and wordgen's `line_parse`, the line of a sentence the pack did not parse, made on a computer whose analyzer
    # is loaded already or installed (its folder not empty): never during a build, as the run above shows
    # (a0.8.5, the function-words brief: and the role a word is read in, wordpack's `roles`, the same way)
    allowed = {"wordpack": {"readings", "ezafes", "choices", "roles"},
               "wordsound": {"taken", "analyzer_readings", "analyzer_choices"},
               "wordgen": {"line_parse"}}
    for mod in ("wordpack", "wordsense", "wordalign", "wordgen", "corpus", "wordsound"):
        with open(os.path.join(ROOT, "lib", mod + ".py"), encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        names = set()

        def walk(node, where):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                where = node.name
            got = set()
            if isinstance(node, ast.Import):
                got = {a.name for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                got = {node.module or ""}
            elif isinstance(node, ast.Call) and getattr(node.func, "attr", getattr(node.func, "id", "")) \
                    in ("import_module", "__import__") and node.args \
                    and isinstance(node.args[0], ast.Constant):
                got = {str(node.args[0].value)}          # importlib.import_module("analyzer") too
            names.update((n, where) for n in got)
            for child in ast.iter_child_nodes(node):
                walk(child, where)
        walk(tree, "")
        me.look.eq(bool({(n, w) for n, w in names if n.startswith("analy") and w not in allowed.get(mod, ())}), False, mod)


class Helps(W.Tree):
    # the match as a0.8.2 made it: fixes.md 6's five rules off here (tests/test_words_fixes_build.py PictureMatch
    # holds each of them on)
    PICT_RULES = ("RULE_PICT_EN_PLAIN_NOUN", "RULE_PICT_OWN_POS", "RULE_PICT_AS_WRITTEN",
                  "RULE_PICT_FUNCTION_WORDS", "RULE_PICT_TYPE56")

    def setUp(self):
        super().setUp()
        for name in self.PICT_RULES:
            p = patch.object(wordpack, name, False)
            p.start()
            self.after(p.stop)

    def arasaac(self, locale, words, facts):
        with open(os.path.join(self.dirs["arasaac"], "index.%s.json" % locale), "w", encoding="utf-8") as f:
            json.dump({"format": 1, "locale": locale, "words": words}, f)
        with open(os.path.join(self.dirs["arasaac"], "pictograms.json"), "w", encoding="utf-8") as f:
            json.dump({"format": 1, "pictograms": facts}, f)


@test("the pack: pictograms topics and shared translations")
@on(Helps)
def _(t, me):
    rows = CANE + FILLER_IT + [
        ("Il cagnolino della mia vicina abbaia tutto il giorno.", "My neighbour's dog barks all day long."),
        ("Il cagnolino dorme nel suo cesto ogni notte.", "The dog sleeps in its basket every night.")]
    me.corpus("it", "en", rows)
    me.dictionary("it", ITALIAN_DICT + [(9, "cagnolino", "noun", "puppy, little dog", [])])
    me.arasaac("en", {"10": [{"k": "dog", "p": "dogs"}], "11": [{"k": "dog"}], "12": [{"k": "cat"}]},
                 {"10": {"f": 0, "c": ["animal", "pet"]}, "11": {"f": 32, "c": ["animal"]},
                  "12": {"f": 0}})
    with open(os.path.join(me.dirs["mt"], "lexnames.en.json"), "w", encoding="utf-8") as f:
        json.dump({"source": "WordNet", "licence": "x", "built": "2026-12-03",
                   "classes": {"dog": ["noun.animal"], "puppy": ["noun.animal"]}}, f)
    c = me.build()
    p = [tuple(r) for r in c.execute("SELECT pid, names, flags FROM pict WHERE key='cane' ORDER BY pid")]
    me.look.eq(p, [(10, 2, 0), (11, 2, 32)])     # the violence bit (32) kept
    topics = {tuple(r) for r in c.execute("SELECT topic, source FROM topic WHERE key='cane'")}
    me.look.has(("animal", "arasaac"), topics)
    me.look.has(("pet", "arasaac"), topics)
    me.look.has(("animal", "wordnet"), topics)          # noun. taken off
    syn = {tuple(r) for r in c.execute("SELECT key, other FROM syn")}
    me.look.has(("cane", "cagnolino"), syn)
    me.look.has(("cagnolino", "cane"), syn)
    has = wordpack.about("it", "en")["has"]
    me.look.eq(has["pictograms"], "en")
    me.look.ok(has["lexnames"])
    # a0.8.0 review, point 8: how many words each topic source named
    me.look.ok(has["topics_by"]["wordnet"] >= 2)       # cane, cagnolino
    me.look.ok(has["topics_by"]["arasaac"] >= 1)
    me.look.eq(has["topics_by"]["wiktionary"], 0)


@test("the pack: pictograms through english for another gloss")
@on(Helps)
@patch.object(wordpack, "RULE_NO_MEANING_FEW", False)
def _(t, me):
    # glossed in French, a word has no English gloss of its own; the dictionary's meanings are
    # English whatever the gloss, so the pictograms (and WordNet's topics) come through them
    me.corpus("it", "fr", [("Il mio cane corre sempre dietro ai gatti.", "Mon chien court toujours après les chats.")])
    me.dictionary("it", ITALIAN_DICT)
    me.arasaac("en", {"10": [{"k": "dog"}]}, {"10": {"f": 0, "c": ["animal"]}})
    c = me.build("it", "fr")
    me.look.eq([r[0] for r in c.execute("SELECT pid FROM pict WHERE key='cane'")], [10])


@test("the pack: a word the own list lacks goes through its english gloss")
@on(Helps)
def _(t, me):
    # owner, 2026-12-03 (C9): word by word, not only for a language with no list at all.  Padre
    # is in the Italian list; cane is not, and its gloss "dog" is in the English one.  Piano
    # ("plan") is a noun, and the English list's "plan" is only the verb: no picture of it
    me.corpus("it", "en", CANE + FILLER_IT + [
        ("Il piano di Tom è molto semplice e chiaro.", "Tom's plan is very simple and clear."),
        ("Il nostro piano per domani è andare al mare.", "Our plan for tomorrow is to go to the sea."),
        ("Mio padre ha un piano per la casa nuova.", "My father has a plan for the new house.")])
    me.dictionary("it", ITALIAN_DICT + [(20, "padre", "noun", "father", ["padri"])])
    me.arasaac("it", {"30": [{"k": "padre", "t": 2}]}, {"30": {"f": 0}, "10": {"f": 0}, "40": {"f": 0}})
    me.arasaac("en", {"30": [{"k": "father", "t": 2}], "10": [{"k": "dog", "t": 2}],
                        "40": [{"k": "plan", "t": 3}]},
                 {"30": {"f": 0}, "10": {"f": 0}, "40": {"f": 0}})
    c = me.build()
    got = {k: sorted(p for (p,) in c.execute("SELECT pid FROM pict WHERE key = ?", (k,)))
           for k in ("padre", "cane", "piano")}
    me.look.eq(got, {"padre": [30], "cane": [10], "piano": []})
    has = wordpack.about("it", "en")["has"]
    me.look.eq(has["pictograms"], "it")
    me.look.eq(has["pictograms_through_en"], 1)


@test("the pack: through english only the pictograms of the word's part of speech")
@on(Helps)
def _(t, me):
    # the noun piano ("plan") is no picture of the verb "to plan"; a keyword without a type
    # (older lists) is kept
    me.corpus("it", "en", CANE + FILLER_IT + [
        ("Il piano di Tom è molto semplice e chiaro.", "Tom's plan is very simple and clear."),
        ("Il nostro piano per domani è andare al mare.", "Our plan for tomorrow is to go to the sea.")])
    me.dictionary("it", ITALIAN_DICT)
    me.arasaac("en", {"10": [{"k": "dog"}], "40": [{"k": "plan", "t": 3}]}, {"10": {"f": 0}, "40": {"f": 0}})
    c = me.build()
    me.look.eq([p for (p,) in c.execute("SELECT pid FROM pict WHERE key='piano'")], [])
    me.look.eq([p for (p,) in c.execute("SELECT pid FROM pict WHERE key='cane'")], [10])


@test("the pack: a grammar word takes only aacs own pictures of grammar")
@on(Helps)
def _(t, me):
    # ARASAAC pictures because, with, against (type 6) for AAC; a conjunction glossed "like"
    # ("such as") is no picture of the verb like (type 3)
    me.corpus("it", "en", CANE + FILLER_IT + [
        ("Resto a casa perché piove molto forte.", "I stay home because it is raining hard."),
        ("Mangio perché ho molta fame stasera.", "I eat because I am very hungry tonight."),
        ("Animali come il cane sono fedeli.", "Animals like the dog are loyal."),
        ("Frutti come la mela sono sani.", "Fruits like the apple are healthy.")])
    me.dictionary("it", ITALIAN_DICT + [(50, "perché", "conj", "because", []),
                                          (51, "come", "conj", "like, such as", [])])
    me.arasaac("en", {"60": [{"k": "because", "t": 6}], "61": [{"k": "like", "t": 3}]},
                 {"60": {"f": 0}, "61": {"f": 0}})
    c = me.build()
    got = {k: [p for (p,) in c.execute("SELECT pid FROM pict WHERE key = ?", (k,))] for k in ("perché", "come")}
    me.look.eq(got, {"perché": [60], "come": []})


@test("the pack: chinese through its simplified spelling and a character as a word")
@on(Helps)
def _(t, me):
    # Tatoeba's Chinese is mostly Traditional, ARASAAC's list Simplified: 說 is found as 说, the
    # spelling its dictionary files as the word itself.  餓 ("hungry") is a "character" entry, as
    # Wiktionary files a one-character word, and still goes through the English list (measured
    # on zh-en: level 1 44% -> 63% with a pictogram)
    rows = [("他說他很餓。", "He said he was very hungry."), ("我說我很餓。", "I said I was very hungry."),
            ("她說她不餓。", "She said she was not hungry."), ("你說你很餓嗎？", "Did you say you were hungry?")]
    # (the dictionary first: it is what cuts unspaced Chinese into words)
    me.dictionary("zh", [(1, "說", "character", "to say; to speak", []),
                           (2, "餓", "character", "hungry", []),
                           (3, "他", "pron", "he", []), (4, "我", "pron", "I", []), (5, "她", "pron", "she", []),
                           (6, "你", "pron", "you", []), (7, "很", "adv", "very", []), (8, "不", "adv", "not", [])])
    me.corpus("zh", "en", rows)
    c = sqlite3.connect(lookup.path_for("zh"))
    c.execute("INSERT INTO form (form, entry_id, note) VALUES ('说', 1, 'another spelling')")
    c.commit()
    c.close()
    me.arasaac("zh", {"70": [{"k": "说", "t": 3}]}, {"70": {"f": 0}, "71": {"f": 0}})
    me.arasaac("en", {"71": [{"k": "hungry", "t": 4}]}, {"70": {"f": 0}, "71": {"f": 0}})
    c = me.build("zh", "en")
    got = {k: [p for (p,) in c.execute("SELECT pid FROM pict WHERE key = ?", (k,))] for k in ("說", "餓")}
    me.look.eq(got, {"說": [70], "餓": [71]})


@test("the pack: the english gloss is read up to a colon or a bracket")
@on(Helps)
def _(t, me):
    # "water: one of the five classical elements" names water; "To be: the copula" no being
    me.corpus("it", "en", CANE + FILLER_IT + [
        ("Il mio cane beve acqua fresca ogni giorno.", "My dog drinks fresh water every day."),
        ("La nonna beve acqua calda la sera.", "Grandma drinks hot water in the evening.")])
    me.dictionary("it", ITALIAN_DICT + [(60, "acqua", "noun", "water: one of the classical elements", []),
                                          (61, "essere", "verb", "To be: the copula", ["è"])])
    me.arasaac("en", {"80": [{"k": "water", "t": 2}], "81": [{"k": "be", "t": 3}]},
                 {"80": {"f": 0}, "81": {"f": 0}})
    c = me.build()
    got = {k: [p for (p,) in c.execute("SELECT pid FROM pict WHERE key = ?", (k,))] for k in ("acqua", "essere")}
    me.look.eq(got, {"acqua": [80], "essere": []})


@test("the pack: wordnet topics of english words come from their own lemma")
@on(Helps)
def _(t, me):
    # a0.8.0 review, point 9: an English word learnt glossed in Italian was looked up by its
    # definition's last word ("to make a loud noise like a dog": dog, noun.animal)
    rows = [("The dogs bark all night in the yard.", "I cani abbaiano tutta la notte nel cortile."),
            ("Why do those dogs bark at the mailman?", "Perché quei cani abbaiano al postino?"),
            ("I heard the dogs bark outside our house.", "Ho sentito i cani abbaiare fuori casa."),
            ("The children run quickly to the school.", "I bambini corrono veloci a scuola."),
            ("We run every morning in the park.", "Corriamo ogni mattina nel parco."),
            ("They run home after the long game.", "Corrono a casa dopo la lunga partita.")]
    me.corpus("en", "it", rows)
    me.dictionary("en", [(1, "bark", "verb", "to make a loud noise like a dog", ["barks"]),
                           (2, "run", "verb", "to move swiftly", ["runs"]),
                           (3, "dog", "noun", "a domestic animal", ["dogs"])])
    with open(os.path.join(me.dirs["mt"], "lexnames.en.json"), "w", encoding="utf-8") as f:
        json.dump({"source": "WordNet", "licence": "x", "built": "2026-12-03", "classes": {
            "bark": ["noun.plant", "verb.communication"], "dog": ["noun.animal"],
            "run": ["noun.act", "verb.motion"], "swiftly": ["adv.all"], "move": ["verb.motion"]}}, f)
    c = me.build("en", "it")
    topics = lambda k: {r[0] for r in c.execute("SELECT topic FROM topic WHERE key=? AND source='wordnet'", (k,))}
    me.look.eq(topics("bark"), {"verb.communication"})     # its own lemma, the verb's class
    me.look.eq(topics("run"), {"verb.motion"})
    me.look.eq(topics("dog"), {"animal"})


@test("the pack: wordnet topic of a verb's gloss is its verb")
@on(Helps)
def _(t, me):
    # "to move swiftly" names move's class, not swiftly's (a generic one, so no topic at all)
    rows = [("Lui sfreccia sempre sulla sua bici rossa.", "He always dashes on his red bike."),
            ("Il treno sfreccia veloce nella notte buia.", "The train dashes fast in the dark night."),
            ("La macchina sfreccia sulla strada bagnata.", "The car dashes along the wet road.")]
    me.corpus("it", "en", rows + FILLER_IT)
    me.dictionary("it", ITALIAN_DICT + [(9, "sfrecciare", "verb", "to move swiftly", ["sfreccia"])])
    with open(os.path.join(me.dirs["mt"], "lexnames.en.json"), "w", encoding="utf-8") as f:
        json.dump({"source": "WordNet", "licence": "x", "built": "2026-12-03", "classes": {
            "move": ["noun.act", "verb.motion"], "swiftly": ["adv.all"]}}, f)
    c = me.build()
    me.look.eq({tuple(r) for r in c.execute("SELECT topic, source FROM topic WHERE key='sfrecciare'")}, {("verb.motion", "wordnet")})


@test("the pack: the learner's own chunks and the video as a topic")
@on(Helps)
def _(t, me):
    me.corpus("it", "en", PIANO_PLAN[:2] + FILLER_IT)
    d = os.path.join(me.dirs["videos"], "italian", "abc123")
    os.makedirs(d)
    with open(os.path.join(d, "video.json"), "w", encoding="utf-8") as f:
        json.dump({"id": "abc123", "title": "Un video", "language": "it", "gloss": "en"}, f)
    segs = [{"start": 0, "chunks": [
                {"fa": "Il mio piano per domani è semplice.", "en": "My plan for tomorrow is simple."}]},
            {"start": 4, "chunks": [
                {"fa": "un piano molto strano e complicato", "en": "a very strange and complicated plan"},
                {"fa": "che nessuno capisce.", "en": "that nobody understands."}]}]
    with open(os.path.join(d, "annotations.json"), "w", encoding="utf-8") as f:
        json.dump({"video": "abc123", "segments": segs}, f)
    c = me.joined()
    own = [s for s in me.sents(c, "piano") if s["source"] == 3]
    me.look.eq({(s["ref"], s["whole"]) for s in own}, {("chunk:abc123:0.0", 1), ("chunk:abc123:1.0", 0)})
    o = json.loads(own[0]["origin"])
    me.look.eq((o["source"], o["kind"], o["book"]), ("chunk", "video", "Un video"))
    me.look.has(("video:abc123",), [tuple(r) for r in c.execute(
        "SELECT topic FROM topic WHERE key='piano'")])
    # the pack itself has nothing of them: they are in the file beside it (lib/wordown.py)
    me.look.eq(c.execute("SELECT COUNT(*) FROM main.sent WHERE source = 3").fetchone()[0], 0)
    # the page names the topic by the video's title, not by its address
    shelf = json.loads(c.execute("SELECT value FROM meta WHERE key='shelf'").fetchone()[0])
    me.look.eq(shelf, {"video:abc123": "Un video"})




class Tables(W.Tree):
    """C10: Wiktionary's translation tables in the English dictionary."""


@test("the pack: an english word glossed in italian has the tables' senses")
@on(Tables)
def _(t, me):
    # en-it: the dictionary's meanings are English definitions; its tables name cane and
    # mascalzone, and the sentences say which is meant
    rows = [("The dog sleeps on the sofa every day.", "Il cane dorme sul divano ogni giorno."),
            ("My dog runs in the park every morning.", "Il mio cane corre nel parco ogni mattina."),
            ("Our dog barks at the postman again.", "Il nostro cane abbaia di nuovo al postino."),
            ("The children run quickly to the school.", "I bambini corrono veloci a scuola."),
            ("We walk every morning in the park.", "Camminiamo ogni mattina nel parco.")]
    me.corpus("en", "it", rows)
    me.dictionary("en", [(3, "dog", "noun", "A mammal of the family Canidae\nA despicable man", ["dogs"])])
    add_tables(lookup.path_for("en"), [(3, 0, 0, "animal", "it", "cane"),
                                       (3, 1, 1, "despicable man", "it", "mascalzone"),
                                       (3, 0, 0, "animal", "it", "Il cane dorme."),   # an example, no word
                                       (3, -1, 2, "male", "it", "cane maschio"),
                                       (3, 0, 0, "animal", "fr", "chien")])
    c = me.build("en", "it")
    me.look.eq(c.execute("SELECT gloss FROM word WHERE key='dog'").fetchone()[0], "cane")
    me.look.eq([tuple(r) for r in c.execute("SELECT shown, dict_sense FROM trans WHERE key='dog'")], [("cane", 0)])
    has = wordpack.about("en", "it")["has"]
    me.look.eq(has["translation_tables"], "senses")
    me.look.eq(has["senses_by"], "tables+corpus")
    me.look.eq(has["table_glosses"], 1)


@test("the pack: an older english dictionary builds as before")
@on(Tables)
@patch.object(wordpack, "RULE_NO_MEANING_FEW", False)
def _(t, me):
    rows = [("The dog sleeps on the sofa every day.", "Il cane dorme sul divano ogni giorno.")]
    me.corpus("en", "it", rows)
    me.dictionary("en", [(3, "dog", "noun", "A mammal of the family Canidae", ["dogs"])])
    c = sqlite3.connect(lookup.path_for("en"))
    c.execute("DROP TABLE translation")
    c.commit()
    c.close()
    c = me.build("en", "it")
    me.look.eq(c.execute("SELECT gloss FROM word WHERE key='dog'").fetchone()[0], "")
    me.look.eq(bool(wordpack.about("en", "it")["has"]["translation_tables"]), False)


# every word of a fixture this small ranks under GRAMMAR_RANK, where the dictionary's gloss leads
# (4.1); micio, a noun of a real pack, does not
@test("the pack: the tables confirm a translation of few sentences")
@on(Tables)
@patch.object(wordpack, "GLOSS_LEAD_RANK", 0)
@OLD_SORTER
def _(t, me):
    # it-en with the English dictionary here: two sentences say "cat" for micio, fewer than
    # the corpus alone keeps a translation on; cat's table names micio
    rows = CANE + FILLER_IT + [("Il micio dorme sempre sul divano rosso.", "The cat always sleeps on the red sofa."),
                               ("Il micio mangia il pesce in cucina.", "The cat eats the fish in the kitchen.")]
    me.corpus("it", "en", rows)
    me.dictionary("it", ITALIAN_DICT + [(30, "micio", "noun", "pussycat", ["mici"])])
    me.dictionary("en", [(1, "cat", "noun", "A domestic feline", ["cats"])])
    add_tables(lookup.path_for("en"), [(1, 0, 0, "animal", "it", "micio")])
    c = me.build()
    me.look.eq([r[0] for r in c.execute("SELECT trans FROM trans WHERE key='micio'")], ["cat"])
    has = wordpack.about("it", "en")["has"]
    me.look.eq(has["translation_tables"], "confirm")
    me.look.eq(has["table_confirmed"], 1)


@test("the pack: a harder word glossed by the tables helps an english sentence")
@on(Tables)
def _(t, me):
    # en-it: zeppelin is in two sentences only (no translation of its own to come), but the
    # tables gloss it "dirigibile": known before the sentences are chosen, as a dictionary's
    # gloss is, so plan takes the sentences with zeppelin in them, glossed on a tap.
    # (Measured on the real en-fa: the guess "three sentences" left level 1 304 of 490 usable)
    own = [("The plan is very good for us today.", "Il piano è molto buono per noi oggi."),
           ("We have a plan for the day now.", "Abbiamo un piano per la giornata adesso.")]
    helped = [("The plan for the zeppelin is good today.", "Il piano per il dirigibile è buono oggi."),
              ("We have a plan for the zeppelin now.", "Abbiamo un piano per il dirigibile adesso.")]
    filler = [("The day is very good for us now.", "La giornata è molto buona per noi adesso."),
              ("We are very good today and now.", "Siamo molto bravi oggi e adesso."),
              ("The new day is for us today.", "Il nuovo giorno è per noi oggi.")]
    rows = own + helped + filler
    me.corpus("en", "it", rows)
    me.dictionary("en", [(3, "plan", "noun", "A set of intended actions", ["plans"]),
                           (4, "zeppelin", "noun", "A rigid airship", ["zeppelins"])])
    add_tables(lookup.path_for("en"), [(3, 0, 0, "intended actions", "it", "piano"),
                                       (4, 0, 0, "airship", "it", "dirigibile")])
    common = []
    for src, _d in rows:
        common += [w for w in corpus.words_of("en", src) if w not in common and w != "zeppelin"]
    with open(os.path.join(me.dirs["corpus"], "en.freq.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(common) + "\n")
    # zeppelin, in no list, ranks last: level 1 is every word but it (the forms grouped first)
    n = me.build("en", "it").execute("SELECT COUNT(*) FROM word").fetchone()[0] - 1
    with patch.object(wordpack, "BAND_EDGES", (n, n + 100, n + 200, n + 300, n + 400)):
        c = me.build("en", "it")
    me.look.eq(c.execute("SELECT level FROM word WHERE key='zeppelin'").fetchone()[0], 2)
    got = me.sents(c, "plan")
    # (the second is a near-duplicate of plan's own "We have a plan for the day now.")
    mine = {x["src"]: x["help"] for x in got}
    me.look.has(helped[0][0], mine)
    me.look.eq([h["gloss"] for h in json.loads(mine[helped[0][0]])], ["dirigibile"])


@test("the pack: a symbol filed as an alternative groups nothing")
@on(Tables)
@patch.object(wordpack, "RULE_NO_MEANING_FEW", False)
def _(t, me):
    # Wiktionary files mR / mr as an "alternative" form of milliroentgen: Mr. was level 1's
    # "milliroentgen" in every English pack.  An alternative spelling of like length still groups
    rows = [("Mr Smith is at home today.", "Il signor Smith è a casa oggi."),
            ("Mr Brown is at work today.", "Il signor Brown è al lavoro oggi."),
            ("The grandad is at home today.", "Il nonno è a casa oggi.")]
    me.corpus("en", "it", rows)
    me.dictionary("en", [(5, "milliroentgen", "noun", "A unit of exposure to radiation", []),
                           (6, "granddad", "noun", "A grandfather", []),
                           (7, "home", "noun", "A dwelling", [])])
    c = sqlite3.connect(lookup.path_for("en"))
    c.executemany("INSERT INTO form (form, entry_id, note) VALUES (?, ?, 'alternative')",
                  [("mR", 5), ("mr", 5), ("grandad", 6)])
    c.commit()
    c.close()
    c = me.build("en", "it")
    key_of = dict(c.execute("SELECT form, key FROM form"))
    me.look.lacks("milliroentgen", key_of.values())
    me.look.eq(key_of.get("grandad"), "granddad")


class ChooseShort(Case):
    """choose(): a short sentence whose harder word's meaning is still a guess does not count
    towards the three a word needs, so a sure one is taken too (the guess may fail at the end,
    help_glosses drops that sentence, and the word was left with two: en-fa level 1, 329 -> 383)."""


@test("the pack: a guessed help does not count towards three")
@on(ChooseShort)
def _(t, me):
    b = wordpack._Builder.__new__(wordpack._Builder)
    b.lens = {"min": 6}
    b.form_key = {"zep": "zep", "blimp": "blimp"}
    b.early_meaning = lambda k: {"zep": True, "blimp": "dirigibile"}[k]     # True: a guess
    b.place = lambda s, w: s.update(words=[s["src"]]) or True
    cands = [{"src": "s%d" % i, "dup": i, "trans": "", "n": 5, "source": 1, "score": i, "ref": "",
              "hard": h} for i, h in enumerate([(), ("zep",), (), ("blimp",), ()])]
    kept = b.choose(cands, None)
    # s0 sure, s1 a guess, s2 sure, s3 sure: three sure ones, then stop
    me.look.eq([s["src"] for s in kept], ["s0", "s1", "s2", "s3"])


class CoreConcepts(W.Tree):
    """C8: the basic concepts (lib/lang/en.concepts.json, the Swadesh list) levels 1-2 have no word for."""


@test("the pack: a concept with no word is seeded from the dictionary and said in meta")
@on(CoreConcepts)
def _(t, me):
    # cane is in the sentences ("dog": covered); no sentence has a word for "fish", and the
    # English dictionary's table names pesce, an Italian entry: it goes into level 1 with no
    # sentence, as a word card, marked by its topic
    me.corpus("it", "en", CANE + FILLER_IT)
    me.dictionary("it", ITALIAN_DICT + [(40, "pesce", "noun", "fish", ["pesci"]),
                                          (41, "nuotare", "verb", "to swim", ["nuota"])])
    me.dictionary("en", [(1, "fish", "noun", "A cold-blooded aquatic vertebrate", ["fishes"]),
                           (2, "fish", "verb", "To try to catch fish", ["fished"])])
    add_tables(lookup.path_for("en"), [(1, 0, 0, "animal", "it", "pesce"), (2, 0, 0, "catch fish", "it", "pescare")])
    c = me.build()
    core = json.loads(dict(c.execute("SELECT key, value FROM meta"))["core"])
    me.look.eq((core["concepts"], core["levels"]), (207, 2))
    me.look.ok(core["covered"] >= 1)
    missing = {m["concept"]: m for m in core["missing"]}
    me.look.lacks("dog", missing)
    me.look.eq((missing["fish"]["status"], missing["fish"]["word"]), ("seeded", "pesce"))
    # the verb concept "to swim" takes the verb the Italian dictionary's first meaning names
    me.look.eq((missing["to swim"]["status"], missing["to swim"]["word"]), ("seeded", "nuotare"))
    me.look.eq(tuple(c.execute("SELECT level, gloss, nsent FROM word WHERE key='pesce'").fetchone()), (1, "fish", 0))
    me.look.eq([tuple(r) for r in c.execute("SELECT topic, source FROM topic WHERE key='pesce'")], [("basic concepts", "core")])
    me.look.eq(wordpack.about("it", "en")["has"]["core_seeded"], core["seeded"])
    # the door teaches it as the word alone (wordgen's form 6), from the dictionary
    import wordgen
    ex = wordgen.make(c, "pesce", None, {"lang": "it", "gloss": "en"}, set(), "s")
    me.look.eq((ex["form"], ex["origin"]["source"]), (6, "dictionary"))
    me.look.has("fish", ex["markdown"])


class OtherScripts(W.Tree):
    pass


@test("the pack: persian keeps the zwnj in the answer")
@on(OtherScripts)
@patch.object(wordpack, "RULE_NO_MEANING_FEW", False)
def _(t, me):
    me.corpus("fa", "en", FA)
    c = me.build("fa", "en")
    got = me.sents(c, "میخواهم")
    me.look.ok(got)
    s = got[0]
    me.look.eq(s["form"], "می‌خواهم")
    me.look.eq(s["src"][s["at"]:s["at"] + s["len"]], "می‌خواهم")
    # کتاب is not found inside کتاب‌ها or کتابخانه
    for s in me.sents(c, "کتاب"):
        me.look.eq(s["form"], "کتاب")
        after = s["src"][s["at"] + s["len"]:]
        me.look.ok(after[:1] in (" ", ""), s["src"])


@test("the pack: a word followed by a mark that folds away is found")
@on(OtherScripts)
def _(t, me):
    # کاملاً folds to کاملا: its tanvin is no letter of a longer word, and the sentence is kept
    rows = [("من کاملاً با تو موافق هستم.", "I completely agree with you."),
            ("این کار کاملاً درست است.", "This work is completely right."),
            ("او کاملاً خسته به خانه آمد.", "He came home completely tired.")] + FA
    me.corpus("fa", "en", rows)
    c = me.build("fa", "en")
    got = me.sents(c, "کاملا")
    me.look.eq(len(got), 3)
    me.look.eq({x["form"] for x in got}, {"کاملا"})


@test("the pack: a name in a script without capitals is told by its translations")
@on(OtherScripts)
def _(t, me):
    # مری is Mary in every sentence Tatoeba has, though the dictionary's مری is the
    # oesophagus; انگلیسی is English, written with a capital too, and its dictionary
    # sense says so; Tom walks through the sentences of دوست without being its name
    # (lane G: the owner's Persian pack taught مری as "oesophagus" with Mary's sentences)
    mary = [("مری امروز به مدرسه رفت.", "Mary went to school today."),
            ("من دیروز مری را در بازار دیدم.", "I saw Mary in the market yesterday."),
            ("فکر می‌کنم مری خیلی خسته است.", "I think Mary is very tired."),
            ("تام و مری با هم کار می‌کنند.", "Tom and Mary work together."),
            ("کتاب مری روی میز است.", "Mary's book is on the table.")]
    english = [("او انگلیسی را خوب صحبت می‌کند.", "He speaks English well."),
               ("من انگلیسی یاد می‌گیرم.", "I am learning English."),
               ("کتاب انگلیسی تو کجاست؟", "Where is your English book?")]
    friend = [("تام دوست خوب من است.", "Tom is my good friend."),
              ("تام یک دوست قدیمی دارد.", "Tom has an old friend."),
              ("تام با دوست خود رفت.", "Tom went with his friend.")]
    me.corpus("fa", "en", mary + english + friend + FA)
    me.dictionary("fa", [(1, "مری", "noun", "oesophagus", []),
                           (2, "انگلیسی", "adj", "English", []),
                           (3, "دوست", "noun", "friend", []),
                           (4, "تام", "name", "Tom", [])])
    c = me.build("fa", "en")
    me.look.eq(c.execute("SELECT 1 FROM word WHERE key='مری'").fetchone(), None)
    me.look.ok(c.execute("SELECT 1 FROM word WHERE key='انگلیسی'").fetchone() is not None)
    me.look.ok(c.execute("SELECT 1 FROM word WHERE key='دوست'").fetchone() is not None)


@test("the pack: the gloss is the sense the sentences use")
@on(OtherScripts)
def _(t, me):
    # به was "quince" first in the dictionary and "to" in nearly every sentence: the owner's Persian
    # pack taught its fourth commonest word as a fruit (lane G).  به was grammar and left out (2026-12-03);
    # since the function-words brief's second round it is taught "to", its own line's; شیر, "lion" first and
    # "milk" in the sentences, keeps the rule.
    milk = [("من هر روز شیر می‌نوشم.", "I drink milk every day."),
            ("شیر در یخچال است.", "The milk is in the fridge."),
            ("این شیر تازه است.", "This milk is fresh."),
            ("او شیر را گرم کرد.", "She warmed the milk."),
            ("من به مدرسه می‌روم.", "I go to school."),
            ("او به خانه رفت.", "He went to the house."),
            ("ما به بازار می‌رویم.", "We are going to the market.")]
    me.corpus("fa", "en", milk + FA)
    me.dictionary("fa", [(1, "شیر", "noun", "lion", []), (2, "شیر", "noun", "milk", []),
                           (3, "به", "noun", "quince", []), (4, "به", "prep", "to; toward", [])])
    c = me.build("fa", "en")
    me.look.eq(c.execute("SELECT gloss FROM word WHERE key='شیر'").fetchone()[0], "milk")
    got = [r[0] for r in c.execute("SELECT shown FROM trans WHERE key='به'")]
    me.look.ok(got and got[0].split(" (")[0] == "to" and "quince" not in got, got)


@test("the pack: japanese is located by its own pieces")
@on(OtherScripts)
def _(t, me):
    entries = [(1, "はし", "noun", "chopsticks", []), (2, "で", "particle", "with", []),
               (3, "私", "pron", "I", []), (4, "は", "particle", "topic marker", []),
               (5, "すし", "noun", "sushi", []), (6, "を", "particle", "object marker", []),
               (7, "食べます", "verb", "to eat", []), (8, "犬", "noun", "dog", []),
               (9, "が", "particle", "subject marker", []), (10, "好き", "adj", "liked", []),
               (11, "です", "verb", "to be", []), (12, "とても", "adv", "very", []),
               (13, "花", "noun", "flower", []), (14, "きれい", "adj", "pretty", [])]
    me.dictionary("ja", entries)
    rows = [("はしで私はすしを食べます。", "I eat sushi with chopsticks."),
            ("私は犬がとても好きです。", "I like dogs very much."),
            ("花はとてもきれいです。", "The flowers are very pretty."),
            ("私は花がとても好きです。", "I like flowers very much.")]
    me.corpus("ja", "en", rows)
    c = me.build("ja", "en")
    got = {s["src"]: s for s in me.sents(c, "すし")}
    s = got["はしで私はすしを食べます。"]
    me.look.eq((s["at"], s["len"], s["form"]), (5, 2, "すし"))
    me.look.eq(json.loads(s["others"])[:3], ["はし", "で", "私"])
    # the particles no sentence translates are grammar, no words of the door (the owner, 2026-12-03); で, whose
    # line says "with" as its sentence does, is taught it (the function-words brief, second round)
    for p in ("は", "を", "が"):
        me.look.eq(c.execute("SELECT 1 FROM word WHERE key=?", (p,)).fetchone(), None, p)
    me.look.eq([r[0] for r in c.execute("SELECT shown FROM trans WHERE key='で'")][:1], ["with"])


# THE READER'S AFFIX RULES AND JOINS IN THE GROUPING (wave 5, the owner's A1 and A2): forms the dictionary lists
# under no headword reach one through lib/lang/<code>.lookup.json, as the reader's lookup reaches them; a name
# is never peeled; Persian's می and نمی and its plural ها written apart are read with their neighbour.
PEDAR = [("پدرم هر روز صبح به کار می‌رود.", "My father goes to work every morning."),
         ("من پدرم را خیلی دوست دارم.", "I love my father very much."),
         ("پدرم دیروز یک ماشین نو خرید.", "My father bought a new car yesterday."),
         ("پدر او معلم یک مدرسه بزرگ است.", "His father is a teacher at a big school.")]
NAKARD = [("او دیروز کارش را تمام نکرد.", "He did not finish his work yesterday."),
          ("علی تکالیفش را هرگز درست نکرد.", "Ali never did his homework right."),
          ("مادرم آن روز هیچ کاری نکرد.", "My mother did nothing that day.")]
MARY = [("ماری امروز به مدرسه رفت.", "Mary went to school today."),
        ("من دیروز ماری را در بازار دیدم.", "I saw Mary in the market yesterday."),
        ("فکر می‌کنم ماری خیلی خسته است.", "I think Mary is very tired."),
        ("تام و ماری با هم کار می‌کنند.", "Tom and Mary work together."),
        ("کتاب ماری روی میز است.", "Mary's book is on the table.")]
SNAKE = [("یک مار بزرگ در باغ بود.", "There was a big snake in the garden."),
         ("مار زیر سنگ پنهان شد.", "The snake hid under the stone."),
         ("من از مار خیلی می‌ترسم.", "I am very afraid of snakes.")]


class Grouping(W.Tree):
    def key_of(self, c, form):
        r = c.execute("SELECT key FROM form WHERE form = ?", (form,)).fetchone()
        return r[0] if r else None


@test("the pack: a form no row names is grouped by the affix rules")
@on(Grouping)
def _(t, me):
    # پدرم (my father) is in no form row: the clitic -am comes off as the reader takes it off, and the
    # sentence is پدر's, the word marked where it stands
    me.corpus("fa", "en", PEDAR + NAKARD + FA)
    me.dictionary("fa", FA_DICT)
    c = me.build("fa", "en")
    me.look.eq(me.key_of(c, "پدرم"), "پدر")
    got = me.sents(c, "پدر")
    me.look.has("پدرم", {s["form"] for s in got})
    for s in got:
        me.look.eq(s["src"][s["at"]:s["at"] + s["len"]], s["form"])


@test("the pack: a verb prefix reaches a verb and nothing else")
@on(Grouping)
def _(t, me):
    # نکرد with na- off is کرد, which is a Kurd as well as the past stem of کردن: na- makes a verb
    # (fa.lookup.json `pos`), so the word is کردن
    me.corpus("fa", "en", PEDAR + NAKARD + FA)
    me.dictionary("fa", FA_DICT)
    c = me.build("fa", "en")
    me.look.eq(me.key_of(c, "نکرد"), "کردن")
    me.look.has("نکرد", {s["form"] for s in me.sents(c, "کردن")})


@test("the pack: a name is not peeled")
@on(Grouping)
def _(t, me):
    # ماری is Mary; with the final -i off it would be مار, a snake, and Mary's sentences the snake's
    me.corpus("fa", "en", MARY + SNAKE + FA)
    me.dictionary("fa", FA_DICT)
    c = me.build("fa", "en")
    me.look.eq(me.key_of(c, "ماری"), None)
    me.look.ok(me.sents(c, "مار"))
    me.look.eq(bool([s for s in me.sents(c, "مار") if "Mary" in s["dst"]]), False)


@test("the pack: a verb prefix written apart is read with its verb")
@on(Grouping)
def _(t, me):
    # می کنم is کردن where it stands, marked as written; می ناب stays wine and pure
    # a pack of rules 5 (or RULE_MEND_TEXT off) keeps the text as written: this pins that path; a0.8.5's mend
    # joins the piece with a ZWNJ at the build (tests/test_words_line_ezafe.py MendAtBuild)
    me.after(setattr, wordpack, "RULE_MEND_TEXT", wordpack.RULE_MEND_TEXT)
    wordpack.RULE_MEND_TEXT = False
    me.corpus("fa", "en", APART + FA)
    me.dictionary("fa", FA_DICT)
    c = me.build("fa", "en")
    me.look.eq(me.key_of(c, "میکنم"), "کردن")
    me.look.eq(me.key_of(c, "می کنم"), "کردن")
    got = [s for s in me.sents(c, "کردن") if s["form"] == "می کنم"]
    me.look.ok(got)
    for s in got:
        me.look.eq(s["src"][s["at"]:s["at"] + s["len"]], "می کنم")
        me.look.lacks("می", json.loads(s["others"]))          # the prefix is no other word of it
    me.look.eq(me.key_of(c, "می"), "می")
    me.look.eq(me.key_of(c, "میناب"), None)
    # the typed answer is right written apart, joined, or with the joiner
    import wordgen
    learning = {"state": {"state": "learning", "step": 0, "due": None}, "history": []}
    for i in range(200):
        ex = wordgen.make(c, "کردن", learning, {"lang": "fa", "gloss": "en"}, set(), "s%d" % i)
        if ex["form"] == 2 and ex["answer"] == "می کنم":
            break
    else:
        me.look.fail("no typed cloze on می کنم")
    for typed in ("می کنم", "میکنم", "می‌کنم"):
        me.look.eq(wordgen.judge("fa", ex["accept"], ex["near"], typed), "right", typed)
    me.look.has("- [w] [میکنم]{tl}", ex["markdown"])


@test("the pack: locate finds a joined form where it is written apart")
@on(Grouping)
def _(t, me):
    b = wordpack._Builder("fa", "en", None, None, None)
    b.apart = {"میکنم": {"می کنم"}}
    src = "من کار می کنم."
    at, n = b.locate(src, "میکنم")
    me.look.eq(src[at:at + n], "می کنم")
    me.look.eq(b.locate(src, "میخورم"), None)


@test("the pack: locate with no forms finds nothing")
@on(Grouping)
def _(t, me):
    # place()'s second try passes the word's forms, which may be none: that stopped a whole de-en build
    # (every outside collection ticked, a0.8.2) on sorting None by its length
    b = wordpack._Builder("de", "en", None, None, None)
    b.apart = {}
    me.look.eq(b.locate("Ich gehe nach Hause.", None, None, []), None)
    me.look.eq(b.locate("Ich gehe nach Hause.", None, None, ()), None)
    at, n = b.locate("Ich gehe nach Hause.", None, None, ["", "gehe"])
    me.look.eq((at, n), (4, 4))


@test("the pack: a plural written apart is read with its word")
@on(Grouping)
def _(t, me):
    # کتاب ها is کتابها, as the reader's spoken pass reads it (spoken.join.suffix_words)
    # a pack of rules 5 (or RULE_MEND_TEXT off) keeps the text as written: this pins that path; a0.8.5's mend
    # joins the piece with a ZWNJ at the build (tests/test_words_line_ezafe.py MendAtBuild)
    me.after(setattr, wordpack, "RULE_MEND_TEXT", wordpack.RULE_MEND_TEXT)
    wordpack.RULE_MEND_TEXT = False
    me.corpus("fa", "en", APART + FA)
    me.dictionary("fa", FA_DICT)
    c = me.build("fa", "en")
    me.look.eq(me.key_of(c, "کتابها"), "کتاب")
    got = [s for s in me.sents(c, "کتاب") if s["form"] == "کتاب ها"]
    me.look.ok(got)
    for s in got:
        me.look.eq(s["src"][s["at"]:s["at"] + s["len"]], "کتاب ها")


@test("the pack: a word the pack joins takes no rank from the frequency list")
@on(Grouping)
def _(t, me):
    # subtitles write ها apart and the list counts it there (22nd in Persian's); the dictionary's
    # ها "yeah" took the rank of every plural and stood at level 1.  Ranked by the sentences left
    # it once the plurals are joined, it comes after the words it is written after
    me.corpus("fa", "en", APART + FA + [("ها، راست می گویی.", "Yeah, you are right.")])
    # (its meaning "yes" here: an interjection with no social word's meaning is no word of the pack, 3.7)
    me.dictionary("fa", FA_DICT + [(9, "ها", "intj", "yes", [])])
    with open(os.path.join(me.dirs["corpus"], "fa.freq.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(["ها", "می", "کتاب", "کار", "پدر"]) + "\n")
    with patch.object(wordpack, "FREQ_COVER", 0.0):
        c = me.build("fa", "en")
    rank = dict(c.execute("SELECT key, rank FROM word"))
    me.look.has("ها", rank)
    me.look.ok(rank["ها"] > rank["کتاب"])
    me.look.ok(rank["ها"] > rank["کار"])


@test("the pack: a german noun written with a capital is no name")
@on(Grouping)
def _(t, me):
    # every German noun is written with a capital mid-sentence: the name test took Frau, Kind and
    # Haus out of the German pack (21,028 words; 28,789 with them), and Tom stays a name
    rows = [("Ich sehe die Frau jeden Tag im Park.", "I see the woman every day in the park."),
            ("Die alte Frau wohnt neben uns.", "The old woman lives next to us."),
            ("Er hilft der Frau mit den Taschen.", "He helps the woman with the bags."),
            ("Heute besucht Tom seine Mutter.", "Today Tom visits his mother."),
            ("Ich habe Tom gestern gesehen.", "I saw Tom yesterday."),
            ("Wir warten hier auf Tom.", "We are waiting here for Tom.")]
    me.corpus("de", "en", rows)
    me.dictionary("de", [(1, "Frau", "noun", "woman", ["Frauen"]), (2, "Mutter", "noun", "mother", []),
                           (3, "Tom", "name", "a male given name", [])])
    c = me.build("de", "en")
    keys = {k for (k,) in c.execute("SELECT key FROM word")}
    me.look.has("frau", keys)
    me.look.lacks("tom", keys)


@test("the pack: a form written small is the verb's and not the capitalised noun's")
@on(Grouping)
def _(t, me):
    # macht is a form of machen where the text writes it small, and Macht "power" only with its capital:
    # the folded form had grouped habe, muss, würde and macht under Habe, Muss, Würde and Macht
    rows = [("Er macht jeden Morgen seine Hausaufgaben.", "He does his homework every morning."),
            ("Sie macht heute einen Kuchen.", "She is making a cake today."),
            ("Das macht mir wirklich Spaß.", "That is really fun for me."),
            ("Was macht dein Bruder jetzt?", "What is your brother doing now?"),
            ("Die Macht des Königs war groß.", "The king's power was great."),
            ("Er hat keine Macht über uns.", "He has no power over us.")]
    me.corpus("de", "en", rows)
    me.dictionary("de", [(1, "machen", "verb", "to make, to do", ["macht", "machte"]),
                           (2, "Macht", "noun", "power, might", ["Mächte"])])
    c = me.build("de", "en")
    me.look.eq(me.key_of(c, "macht"), "machen")


@test("the pack: a name behind an elision is kept and a surname page is not a name")
@on(Grouping)
def _(t, me):
    # dell'India is one token written small first: the capital after the apostrophe makes it a name, so
    # it is not peeled to indio; dell'acqua is the surname Dell'Acqua's page in the dictionary, and in
    # its sentences "of the water", so it is acqua's
    rows = [("Ho letto la storia dell'India ieri sera.", "I read the history of India last night."),
            ("Il clima dell'India è molto caldo d'estate.", "India's climate is very hot in summer."),
            ("La capitale dell'India è una città enorme.", "The capital of India is a huge city."),
            ("Vorrei un bicchiere dell'acqua fresca, per favore.", "I would like a glass of the fresh water, please."),
            ("La temperatura dell'acqua è perfetta oggi.", "The water's temperature is perfect today."),
            ("Il colore dell'acqua del lago è verde.", "The colour of the lake's water is green.")]
    me.corpus("it", "en", rows + CANE + FILLER_IT)
    me.dictionary("it", ITALIAN_DICT + [(21, "acqua", "noun", "water", []),
                                          (22, "indio", "adj", "Indian (of the Americas)", ["india"]),
                                          (23, "Dell'Acqua", "name", "a surname", [])])
    c = me.build()
    me.look.eq(me.key_of(c, "dell'acqua"), "acqua")
    me.look.eq(me.key_of(c, "dell'india"), None)


@test("the pack: an abbreviation row or a lone letter groups nothing")
@on(Grouping)
def _(t, me):
    # ad is "to" before a vowel and the initialism of amministratore delegato; c is the letter's page and
    # cavallo's abbreviation: neither row makes the sentence that word's (lane Q: lira and cavallo ranked
    # among Italian's forty commonest words through l and c)
    rows = [("Domani vado ad abitare in una casa nuova.", "Tomorrow I am going to live in a new house."),
            ("Lui ha insegnato ad ascoltare ai suoi figli.", "He taught his children to listen."),
            ("Siamo andati ad Ancona con il treno.", "We went to Ancona by train."),
            ("La lettera c si scrive come in inglese.", "The letter c is written as in English."),
            ("Nel mio nome la c è sempre dura.", "In my name the c is always hard."),
            ("Questa c sembra quasi una o qui.", "This c looks almost like an o here.")]
    me.corpus("it", "en", rows + CANE + FILLER_IT)
    me.dictionary("it", ITALIAN_DICT + [(31, "amministratore delegato", "noun", "chief executive", ["ad"]),
                                          (32, "a", "prep", "to, at", ["ad"]),
                                          (33, "cavallo", "noun", "horse", ["c"]),
                                          (34, "c", "character", "the letter c", [])])
    import sqlite3
    d = sqlite3.connect(lookup.path_for("it"))
    d.execute("UPDATE form SET note = 'abbreviation, initialism' WHERE form = 'ad' AND entry_id = 31")
    d.execute("UPDATE form SET note = 'abbreviation spelling' WHERE form = 'c' AND entry_id = 33")
    d.execute("UPDATE form SET note = 'alternative' WHERE form = 'ad' AND entry_id = 32")
    d.commit()
    d.close()
    c = me.build()
    # (a, a preposition, is grammar and left out of the pack; ad is no other word's)
    me.look.ok(me.key_of(c, "ad") != "amministratore delegato")
    me.look.eq(bool(me.sents(c, "amministratore delegato")), False)
    me.look.eq(me.key_of(c, "c"), None)
    me.look.eq(bool(me.sents(c, "cavallo")), False)


@test("the pack: italian forms reach their word through the rules")
@on(Grouping)
def _(t, me):
    # comprata is in no form row; its feminine -a comes off and the participle's -o goes back (it.lookup.json)
    rows = [("La casa è stata comprata da mio padre ieri.", "The house was bought by my father yesterday."),
            ("Quella macchina rossa è stata comprata a Roma.", "That red car was bought in Rome."),
            ("La torta è stata comprata stamattina in centro.", "The cake was bought this morning downtown.")]
    me.corpus("it", "en", rows + CANE + FILLER_IT)
    me.dictionary("it", ITALIAN_DICT + [(20, "comprare", "verb", "to buy", ["comprato", "compro"])])
    c = me.build()
    me.look.eq(me.key_of(c, "comprata"), "comprare")
    me.look.has("comprata", {s["form"] for s in me.sents(c, "comprare")})


class WhichWord(W.Tree):
    """a0.8.0's second round, lane B: the word a form belongs to (2.1-2.5, 3.3) and what is a word of the
    pack (3.1, 3.2, 3.4, 3.5, 3.7, 7.2)."""

    def loaded(self, code, gloss="en"):
        """A builder that has read the words (gloss_pass and load_words), as the build does first."""
        b = wordpack._Builder(code, gloss, lambda *_a: None, None, None)
        b.c = wordpack._ro(corpus.path_for(code, gloss))
        self.after(b.c.close)
        tabs = wordpack._tables(b.c)
        b.numbers = {"src_no", "dst_no"} <= wordpack._cols(b.c, "pair")
        b.pivots = {"pivot", "ptok"} <= tabs
        b.gloss_pass(lambda _x: None)
        b.load_words(lambda _x: None)
        return b

    def key_of(self, c, form):
        r = c.execute("SELECT key FROM form WHERE form = ?", (form,)).fetchone()
        return r[0] if r else None

    # -- 2.1: the sentences say which word -----------------------------------------------------------
    CA_SOC = [("Jo soc el teu amic de sempre.", "I am your friend forever."),
              ("Ara soc molt feliç aquí.", "Now I am very happy here."),
              ("No soc el teu germà gran.", "I am not your older brother."),
              ("Avui soc a casa tot el dia.", "Today I am at home all day."),
              ("Encara soc jove per això.", "I am still young for that."),
              ("Potser soc massa cansat ara.", "Maybe I am too tired now.")]

    CA_FILL = [("El gat dorm al sofà.", "The cat sleeps on the sofa."),
               ("La nena llegeix un llibre.", "The girl reads a book."),
               ("Mengem pa cada matí.", "We eat bread every morning."),
               ("El tren surt a les vuit.", "The train leaves at eight."),
               ("Tinc una casa nova.", "I have a new house."),
               ("Ell escriu una carta.", "He writes a letter.")]

    CA_DICT = [(1, "soc", "noun", "stump, stub", ["socs"]),
               (2, "ser", "verb", "to be", ["soc", "és", "som", "era"]),
               (3, "gat", "noun", "cat", []), (4, "llibre", "noun", "book", [])]

    # -- 2.2: German case, sentence by sentence ------------------------------------------------------
    DE_MACHT = [("Er macht jeden Morgen seine Hausaufgaben.", "He does his homework every morning."),
                ("Sie macht heute einen Kuchen.", "She is making a cake today."),
                ("Was macht dein Bruder jetzt?", "What is your brother doing now?"),
                ("Das macht er immer so.", "He always does that like that."),
                ("Er hat keine Macht über uns.", "He has no power over us."),
                ("Die Macht des Königs war groß.", "The king's power was great."),
                ("Macht ist nicht alles im Leben.", "Power is not everything in life."),
                ("Macht euch keine Sorgen.", "Do not worry.")]

    DE_DICT = [(1, "machen", "verb", "to make, to do", ["macht", "machte"]),
               (2, "Macht", "noun", "power, might", ["Mächte"]),
               (3, "Sorge", "noun", "worry, care", ["Sorgen"])]

    # many translations say "do" whatever their Persian is: "to do" is in them by chance as often as not
    FA_DO = [("تو امروز خیلی %s دیدی." % w, "Do you see the %s today?" % w)
             for w in ("خانه", "باغ", "دریا", "کوه", "شهر", "رود", "ماه", "ابر", "گل", "سنگ",
                       "درخت", "اسب", "سگ", "گربه", "میز", "در", "راه", "پل", "دشت", "برف")]


@test("the pack: a form whose sentences all say another word is that word")
@on(WhichWord)
def _(t, me):
    # Catalan soc has a page of its own (a stump) and is "I am" in every sentence: ser's, not the stump's
    me.corpus("ca", "en", me.CA_SOC + me.CA_FILL)
    me.dictionary("ca", me.CA_DICT)
    b = me.loaded("ca")
    me.look.eq(b.form_key["soc"], "ser")
    me.look.eq(b.regrouped.get("soc"), "ser")
    me.look.eq(b.contested["soc"], {"soc": 0, "ser": 6})


@test("the pack: a word whose own spelling went to another word takes no list rank from it")
@on(WhichWord)
def _(t, me):
    # the list's line of soc is ser's once soc is ser's: the stump, left with its plural, ranks by the corpus
    me.corpus("ca", "en", me.CA_SOC + me.CA_FILL + [("Hi ha socs al bosc.", "There are stumps in the wood.")])
    me.dictionary("ca", me.CA_DICT)
    with open(os.path.join(me.dirs["corpus"], "ca.freq.txt"), "w", encoding="utf-8") as f:
        f.write("soc\nel\nun\n")
    with patch.object(wordpack, "FREQ_COVER", 0.0):
        b = me.loaded("ca")
    me.look.eq(b.words["ser"].freq, 1)
    me.look.eq(b.words["soc"].freq, None)
    me.look.ok(b.words["soc"].rank > b.words["ser"].rank)


@test("the pack: a regrouped form is found under its word only")
@on(WhichWord)
def _(t, me):
    # the pack's form table gives soc to ser alone: the stump, kept for its plural, is not found by it
    me.corpus("ca", "en", me.CA_SOC + me.CA_FILL + [("Hi ha socs al bosc.", "There are stumps in the wood."),
                                                          ("Els socs són vells.", "The stumps are old."),
                                                          ("Cremem els socs secs.", "We burn the dry stumps.")])
    me.dictionary("ca", me.CA_DICT)
    c = me.build("ca", "en")
    me.look.eq(sorted(k for (k,) in c.execute("SELECT key FROM form WHERE form = 'soc'")), ["ser"])
    me.look.eq(me.key_of(c, "socs"), "soc")


@test("the pack: english i is a pronoun and no name")
@on(WhichWord)
def _(t, me):
    rows = [("Tom and I went home.", "Tom e io siamo andati a casa."),
            ("Yesterday I saw a dog.", "Ieri io ho visto un cane."),
            ("Now I am tired.", "Ora io sono stanco."),
            ("Today I work at home.", "Oggi io lavoro a casa.")]
    me.corpus("en", "it", rows + [(e, i) for i, e in FILLER_IT])
    me.dictionary("en", [(3, "I", "pron", "The speaker or writer", []), (4, "i", "character", "the letter i", [])])
    add_tables(lookup.path_for("en"), [(3, 0, 0, "the speaker", "it", "io")])
    c = me.build("en", "it")
    me.look.has("i", {k for (k,) in c.execute("SELECT key FROM word")})


@test("the pack: a headword in another script groups no form of the language")
@on(WhichWord)
def _(t, me):
    # the Chinese dictionary lists 苏 as a form of "so" (a romanised page): a form of the language's own
    # script is no form of a headword written in another one (3.5); here in Hindi, whose corpus cuts here
    rows = [("मैं घर जा रहा हूँ।", "I am going home."), ("वह घर पर है।", "He is at home."),
            ("हमारा घर बड़ा है।", "Our house is big.")]
    me.corpus("hi", "en", rows)
    me.dictionary("hi", [(1, "ghar", "romanization", "romanization of घर", ["घर"]),
                           (2, "so", "noun", "a Latin page", ["घर"])])
    b = me.loaded("hi")
    me.look.ok(b.form_key.get("घर") != "so")
    me.look.lacks("so", b.words)


@test("the pack: a word made from an affix's entry is written as its word")
@on(WhichWord)
def _(t, me):
    me.corpus("en", "it", [("The gate is open.", "Il cancello è aperto.")])
    me.dictionary("en", [(1, "-gate", "suffix", "a scandal", []), (2, "gate", "noun", "a door in a fence", [])])
    b = me.loaded("en", "it")
    w = b._word_for(1, {})
    me.look.eq((w.key, w.head, w.entries), ("gate", "gate", [2]))


@test("the pack: a form whose sentences say its own page stays there")
@on(WhichWord)
def _(t, me):
    rows = [("Vam tallar el soc vell.", "We cut the old stump."),
            ("El soc del pi és gran.", "The pine stump is big."),
            ("Seu sobre el soc, si us plau.", "Sit on the stump, please.")]
    me.corpus("ca", "en", rows + me.CA_FILL)
    me.dictionary("ca", me.CA_DICT)
    b = me.loaded("ca")
    me.look.eq(b.form_key["soc"], "soc")
    me.look.lacks("soc", b.regrouped)


@test("the pack: a german noun and a verb form are told apart by the capital and the translation")
@on(WhichWord)
def _(t, me):
    # macht is machen's where it is written small; Macht "power" is the noun's mid-sentence, and at a
    # sentence's start where the translation says power ("Macht ist nicht alles"); "Macht euch keine
    # Sorgen" says neither and goes with the form's habit, which is small
    me.corpus("de", "en", me.DE_MACHT)
    me.dictionary("de", me.DE_DICT)
    c = me.build("de", "en")
    noun = {s["dst"] for s in me.sents(c, "macht")}
    verb = {s["dst"] for s in me.sents(c, "machen")}
    me.look.eq(noun, {"He has no power over us.", "The king's power was great.",
                            "Power is not everything in life."})
    me.look.has("He does his homework every morning.", verb)
    me.look.eq(bool(noun & verb), False)
    for s in me.sents(c, "macht"):
        me.look.eq(s["src"][s["at"]:s["at"] + s["len"]], "Macht")
    me.look.eq(wordpack.about("de", "en")["has"]["split_by_case"], 3)


@test("the pack: a persian colloquial form stays a word of its own")
@on(WhichWord)
def _(t, me):
    # S1 Decided 7 (2026-12-04): Persian colloquial forms stay words of their own; the reader's normaliser
    # (lib/spoken.py), which reads کنه as کند, groups nothing in a pack.  کنه is "(he) does" in every
    # sentence here, and still it is کنه's, never کردن's -- the dictionary does not make it a form of کردن
    rows = [("نمی دونم چی کار کنه.", "I don't know what he should do."),
            ("اون باید این کار رو کنه.", "He has to do this."),
            ("بذار هر کاری می خواد کنه.", "Let him do whatever he wants.")]
    me.corpus("fa", "en", rows + FA)
    me.dictionary("fa", [e for e in FA_DICT if e[1] != "کردن"] + [(2, "کردن", "verb", "to do", ["کرد", "کنم", "کند"]),
                                                            (50, "کنه", "noun", "tick (arachnid)", [])])
    b = me.loaded("fa")
    me.look.eq(b.form_key["کنه"], "کنه")
    me.look.lacks("کنه", b.regrouped)
    me.look.lacks("کردن", b.contested.get("کنه", {}))


@test("the pack: a form whose own page no sentence names goes to the word the table inflects it from")
@on(WhichWord)
def _(t, me):
    # کرد is "Kurd" on its own page and the past of کردن in its forty sentences; a compound verb's
    # translation seldom says "do" (3 of 40), and "do" is in half the corpus's translations anyway
    verbs = ("سعی", "دعوت", "شروع", "صحبت", "کار", "فکر", "گریه", "عادت", "پیدا", "باور")
    rows = [("او دیروز %s کرد و رفت %d." % (verbs[i % 10], i), "She tried and left %d." % i) for i in range(37)]
    rows += [("او کار را کرد %d." % i, "He did do the work %d." % i) for i in range(3)]
    me.corpus("fa", "en", rows + me.FA_DO + FA)
    me.dictionary("fa", FA_DICT)
    b = me.loaded("fa")
    me.look.eq(b.contested["کرد"]["کرد"], 0)
    me.look.eq(b.form_key["کرد"], "کردن")


@test("the pack: a form of several headwords with one meaning is contested")
@on(WhichWord)
def _(t, me):
    # نیست is a form of هست, بودن and هستن, all "to be", and of its own page "annihilated": two readings
    # under four headwords -- not a paradigm the sentences cannot tell apart
    rows = [("او امروز اینجا نیست %d." % i, "He is not here today %d." % i) for i in range(12)]
    me.corpus("fa", "en", rows + FA)
    me.dictionary("fa", FA_DICT + [(60, "نیست", "adj", "annihilated", []),
                                     (61, "هست", "verb", "there is, is", ["نیست"]),
                                     (62, "بودن", "verb", "to be", ["نیست", "باشد"]),
                                     (63, "هستن", "verb", "to be", ["نیست"]),
                                     (64, "است", "verb", "is", ["نیست"])])
    b = me.loaded("fa")
    # the four "to be" are one reading, named in every sentence; its own page in none
    me.look.eq(b.contested["نیست"], {"نیست": 0, "هست": 12, "بودن": 12, "هستن": 12, "است": 12})
    # and among the one reading's headwords the one the corpus itself writes most (است, in FA) is chosen
    # (`by_dict`: its own page first, then the headword's count in the corpus, then the dictionary's order)
    me.look.eq(b.form_key["نیست"], "است")


@test("the pack: an ok is a social word")
@on(WhichWord)
def _(t, me):
    # باشه "Used to indicate acknowledgement or acceptance. OK" is taught, as yes and hello are
    rows = [("باشه، بریم %d." % i, "OK, let's go %d." % i) for i in range(4)]
    me.corpus("fa", "en", rows + FA)
    me.dictionary("fa", FA_DICT + [(70, "باشه", "intj", "Used to indicate acknowledgement or acceptance. OK", []),
                                     (71, "باشه", "noun", "sparrowhawk", [])])
    b = me.loaded("fa")
    me.look.has("باشه", b.words)
    me.look.eq(bool(b.interjections), False)
    # and it is glossed "OK", the note's own gloss, not its other page's sparrowhawk
    c = me.build("fa", "en")
    me.look.eq(c.execute("SELECT gloss FROM word WHERE key = 'باشه'").fetchone()[0], "OK")


@test("the pack: an arabic form with a word attached goes to the peeled word")
@on(WhichWord)
def _(t, me):
    # وقد has a page of its own (to kindle); "and he has ..." in its sentences is قد after و
    rows = [("وقد وصل الرجل الى البيت.", "And the man has arrived home."),
            ("وقد قال ذلك امس.", "And he has said that yesterday."),
            ("وقد ذهبت الى المدرسة.", "And she has gone to school."),
            ("وقد اكل الولد الخبز.", "And the boy has eaten the bread."),
            ("وقد كتب رسالة طويلة.", "And he has written a long letter."),
            ("وقد شرب الماء البارد.", "And he has drunk the cold water."),
            ("وقد فتح الباب ببطء.", "And he has opened the door slowly."),
            ("وقد نام الطفل مبكرا.", "And the child has slept early."),
            ("وقد رأيت القمر الليلة.", "And I have seen the moon tonight."),
            ("وقد سمعت الخبر اليوم.", "And I have heard the news today.")]
    fill = [("البيت كبير.", "The house is big."), ("الولد صغير.", "The boy is small."),
            ("الماء بارد.", "The water is cold."), ("القمر جميل.", "The moon is beautiful."),
            ("الرجل طويل.", "The man is tall."), ("الكتاب جديد.", "The book is new.")] * 3
    me.corpus("ar", "en", rows + fill)
    me.dictionary("ar", [(1, "وقد", "verb", "to kindle, to light (a fire)", []),
                           (2, "قد", "particle", "has, have (with the perfect)\nmay, might", []),
                           (3, "بيت", "noun", "house", []), (4, "ماء", "noun", "water", [])])
    b = me.loaded("ar")
    me.look.eq(b.form_key["وقد"], "قد")


@test("the pack: a page that is only another word's spelling joins that word")
@on(WhichWord)
def _(t, me):
    # bel is "preconsonantal form of bello": its sentences, its rank and its gloss are bello's
    rows = [("Che bel giorno oggi!", "What a beautiful day today!"),
            ("Ha un bel giardino.", "He has a beautiful garden."),
            ("Il tempo è bello.", "The weather is beautiful.")]
    me.corpus("it", "en", rows + CANE + FILLER_IT)
    me.dictionary("it", ITALIAN_DICT + [(60, "bello", "adj", "beautiful, nice", ["bella"]),
                                          (61, "bel", "adj", "preconsonantal form of bello", [])])
    c = me.build()
    me.look.eq(me.key_of(c, "bel"), "bello")
    me.look.eq(c.execute("SELECT 1 FROM word WHERE key = 'bel'").fetchone(), None)
    me.look.has("bel", {s["form"] for s in me.sents(c, "bello")})


@test("the pack: a spelling's page joins its word in every language")
@on(WhichWord)
def _(t, me):
    # 2.5 "For every language": Hindi's nuqtaless forms (the brief's own), Persian's unhamzated one,
    # English's alternative spelling -- each page's sentences are its word's, and it is no word apart
    cases = {
        "hi": ([("मुझे पानी की जरूरत है।", "I need water."), ("उसे मदद की जरूरत है।", "He needs help."),
                ("हमें समय की ज़रूरत है।", "We need time."), ("यह घर बड़ा है।", "This house is big."),
                ("वह घर पर है।", "He is at home.")],
               [(1, "ज़रूरत", "noun", "need, necessity", []), (2, "जरूरत", "noun", "nuqtaless form of ज़रूरत", []),
                (3, "घर", "noun", "house, home", [])], "जरूरत", "ज़रूरत"),
        "fa": ([("این کار استمنا است.", "This act is masturbation."), ("او از استمنا گفت.", "He spoke of masturbation."),
                ("کتاب استمناء را خواند.", "He read the book on masturbation."), ("این کتاب خوب است.", "This book is good."),
                ("کتاب روی میز است.", "The book is on the table.")],
               [(1, "استمناء", "noun", "masturbation", []), (2, "استمنا", "noun", "unhamzated form of استمناء", []),
                (3, "کتاب", "noun", "book", [])], "استمنا", "استمناء"),
        "en": ([("The colour of the sky is blue.", "Il colore del cielo è blu."),
                ("What colour is your car?", "Di che colore è la tua macchina?"),
                ("I like the color red.", "Mi piace il colore rosso."), ("The sky is blue.", "Il cielo è blu."),
                ("My car is red.", "La mia macchina è rossa.")],
               [(1, "color", "noun", "The property of light", []), (2, "colour", "noun", "Alternative spelling of color", []),
                (3, "sky", "noun", "The air above", [])], "colour", "color")}
    for code, (rows, entries, form, word) in cases.items():
        with me.look.sub(code):
            me.tearDown()
            me.setUp()
            gloss = "it" if code == "en" else "en"
            me.corpus(code, gloss, rows)
            me.dictionary(code, entries)
            with patch.object(wordpack, "GRAMMAR_RANK", 0):
                c = me.build(code, gloss)
            me.look.eq(me.key_of(c, form), word)
            me.look.eq(c.execute("SELECT 1 FROM word WHERE key = ?", (form,)).fetchone(), None)
            me.look.has(form, {s["form"] for s in me.sents(c, word)})


@test("the pack: an english name with a noun page is a name")
@on(WhichWord)
def _(t, me):
    # George has a page as a noun too (a slang word); English does not write its nouns with a capital, so
    # the name test is asked, and its capital mid-sentence says name
    rows = [("I saw George at the station yesterday.", "Ho visto George alla stazione ieri."),
            ("Tell George that dinner is ready.", "Di' a George che la cena è pronta."),
            ("We are waiting for George here.", "Aspettiamo George qui."),
            ("The dog sleeps on the sofa.", "Il cane dorme sul divano."),
            ("My dog is very old.", "Il mio cane è molto vecchio."),
            ("Your dog runs fast.", "Il tuo cane corre veloce.")]
    me.corpus("en", "it", rows)
    me.dictionary("en", [(1, "George", "noun", "an automatic pilot (slang)", []),
                           (2, "George", "name", "a male given name", []),
                           (3, "dog", "noun", "a domesticated canine", ["dogs"])])
    c = me.build("en", "it")
    keys = {k for (k,) in c.execute("SELECT key FROM word")}
    me.look.lacks("george", keys)


@test("the pack: a german word with a noun page among others is no name")
@on(WhichWord)
def _(t, me):
    # plan is the adjective "flat" and Plan "plan": one word, written with its capital mid-sentence
    rows = [("Wir haben einen Plan für morgen.", "We have a plan for tomorrow."),
            ("Der Plan ist sehr einfach.", "The plan is very simple."),
            ("Er hat keinen guten Plan.", "He has no good plan."),
            ("Ich mag deinen Plan nicht.", "I don't like your plan.")]
    me.corpus("de", "en", rows)
    me.dictionary("de", [(1, "plan", "adj", "flat, level", []), (2, "Plan", "noun", "plan, scheme", ["Pläne"])])
    c = me.build("de", "en")
    me.look.has("plan", {k for (k,) in c.execute("SELECT key FROM word")})


@test("the pack: a german noun with a name page that its translation keeps is a name")
@on(WhichWord)
def _(t, me):
    # Charlotte is a dessert's page and a name's: the translation writes Charlotte as it is, so a name;
    # Zeit has a name's page (the newspaper) and is "time" in the translation, so a word
    rows = [("Ich habe Charlotte gestern gesehen.", "I saw Charlotte yesterday."),
            ("Wir warten auf Charlotte.", "We are waiting for Charlotte."),
            ("Das Buch gehört Charlotte.", "The book belongs to Charlotte."),
            ("Ich habe keine Zeit heute.", "I have no time today."),
            ("Wir haben viel Zeit.", "We have a lot of time."),
            ("Die Zeit vergeht schnell.", "Time passes quickly.")]
    me.corpus("de", "en", rows)
    me.dictionary("de", [(1, "Charlotte", "noun", "charlotte (dessert)", []),
                           (2, "Charlotte", "name", "a female given name", []),
                           (3, "Zeit", "noun", "time", ["Zeiten"]), (4, "Zeit", "name", "a newspaper", []),
                           (5, "Buch", "noun", "book", [])])
    c = me.build("de", "en")
    keys = {k for (k,) in c.execute("SELECT key FROM word")}
    me.look.lacks("charlotte", keys)
    me.look.has("zeit", keys)


@test("the pack: a word with a grammar page stays when its sentences use a content meaning")
@on(WhichWord)
def _(t, me):
    # know has a page as a particle too (y'know); its sentences say sai and sa, which the Italian
    # dictionary gives as forms of sapere, the word the verb's table names.  I is a pronoun and stays
    rows = [("I know the answer.", "Io so la risposta."),
            ("Do you know where he is?", "Sai dove si trova?"),
            ("You know that I am right.", "Sai che ho ragione."),
            ("You know my sister.", "Sai mia sorella."),
            ("You know the city well.", "Sai bene la città."),
            ("She does not know the way.", "Lei non sa la strada."),
            ("He does not know my name.", "Lui non sa il mio nome."),
            ("I know your brother.", "Io so tuo fratello.")]
    me.corpus("en", "it", rows + [(e, i) for i, e in FILLER_IT])
    me.dictionary("en", [(1, "know", "verb", "To perceive the truth of something.", ["knows", "knew"]),
                           (2, "know", "particle", "(colloquial) Used as a filler: you know", []),
                           (3, "I", "pron", "The speaker or writer", []),
                           (4, "I", "particle", "(dialectal) in", [])])
    add_tables(lookup.path_for("en"), [(1, 0, 0, "be certain", "it", "sapere"),
                                       (3, 0, 0, "the speaker", "it", "io")])
    me.dictionary("it", [(1, "sapere", "verb", "to know", ["so", "sai", "sa", "sanno"])])
    c = me.build("en", "it")
    keys = {k for (k,) in c.execute("SELECT key FROM word")}
    me.look.has("know", keys)
    me.look.has("i", keys)


@test("the pack: a numeral stays whatever its other pages and up keeps its adverb")
@on(WhichWord)
def _(t, me):
    # 3.1: "A pronoun and a numeral always stay": one also has a particle's page ("a, an"), and every
    # sentence translates it un/uno, an Italian article -- the grammar line named in each -- and it stays.
    # up, a preposition and an adverb, stays with sentences that say su (one of 3.1's list: know, can, out,
    # up, off, one, times)
    rows = [("I have one dog.", "Ho un cane."), ("Give me one book.", "Dammi un libro."),
            ("She has one brother.", "Lei ha un fratello."), ("We want one apple.", "Vogliamo una mela."),
            ("Look up.", "Guarda su."), ("Go up now.", "Vai su adesso."), ("Come up here.", "Vieni su qui."),
            ("The dog is big.", "Il cane è grande."), ("The book is old.", "Il libro è vecchio.")]
    me.corpus("en", "it", rows + [(e, i) for i, e in FILLER_IT])
    me.dictionary("en", [(1, "one", "num", "The number 1.", []),
                           (2, "one", "particle", "a, an (indefinite)", []),
                           (3, "up", "prep", "From a lower to a higher point on.", []),
                           (4, "up", "adv", "To a higher place.", []),
                           (5, "dog", "noun", "A mammal.", []), (6, "book", "noun", "A collection of pages.", [])])
    add_tables(lookup.path_for("en"), [(2, 0, 0, "indefinite", "it", "uno"), (2, 0, 0, "indefinite", "it", "un"),
                                       (4, 0, 0, "higher", "it", "su"), (5, 0, 0, "animal", "it", "cane"),
                                       (6, 0, 0, "pages", "it", "libro")])
    c = me.build("en", "it")
    keys = {k for (k,) in c.execute("SELECT key FROM word")}
    me.look.has("one", keys)
    me.look.has("up", keys)


@test("the pack: a gloss verb's forms are all read however many")
@on(WhichWord)
def _(t, me):
    # potere has 256 forms in the Italian dictionary and posso came after the 200th: can, whose
    # sentences say posso and puoi, was left out as grammar for its page as a particle
    rows = [("I can swim.", "Posso nuotare."), ("I can see the sea.", "Posso vedere il mare."),
            ("Can you help me?", "Puoi aiutarmi?"), ("You can come.", "Puoi venire."),
            ("I can read the book.", "Posso leggere il libro."),
            ("You can stay here.", "Puoi restare qui.")]
    me.corpus("en", "it", rows + [(e, i) for i, e in FILLER_IT])
    me.dictionary("en", [(1, "can", "verb", "To be able to.", ["could"]),
                           (2, "can", "particle", "(dialectal) a particle", [])])
    add_tables(lookup.path_for("en"), [(1, 0, 0, "be able", "it", "potere")])
    many = ["poter%03d" % i for i in range(300)]
    me.dictionary("it", [(1, "potere", "verb", "to be able", many + ["posso", "puoi"])])
    c = me.build("en", "it")
    me.look.has("can", {k for (k,) in c.execute("SELECT key FROM word")})


@test("the pack: a list word the corpus barely has ranks by the corpus")
@on(WhichWord)
def _(t, me):
    # the list puts t (don't cut at the apostrophe) third; the corpus has it once among words that have
    # hundreds: it ranks where the corpus's counts fall to one
    import itertools
    letters = "bcdfglmnprstvz"
    names = ["".join(p) + "a" for p in itertools.product(letters, "aeiou", "lnr")][:150]
    rows = []
    for i, w in enumerate(names):
        rows += [("%s %s." % (w, w), "%s." % w)] * max(1, 150 - i)
    rows.append(("ott ott t.", "t."))
    me.corpus("it", "en", rows)
    with open(os.path.join(me.dirs["corpus"], "it.freq.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(names[:2] + ["t"] + names[2:]) + "\n")
    b = me.loaded("it")
    me.look.eq(b.words[names[0]].rank, 1)
    me.look.ok(b.words["t"].rank > 140)
    me.look.has("t", b.list_moved)
    me.look.lacks(names[2], b.list_moved)
    me.look.eq(b.has["list_ranks_not_believed"], len(b.list_moved))


@test("the pack: a split word ranks beside a word the corpus moved past the list")
@on(WhichWord)
def _(t, me):
    # German (2.2's noun split from a verb form): a split word's rank is read from the
    # list's neighbours, and one of them had just been moved past the end of the list (freq None): the
    # build stopped on None + 0.5.  Every count a split word may have gets a rank or None, never an error
    import types
    def word(k, freq, count):
        return types.SimpleNamespace(key=k, freq=freq, count=count)
    fake = types.SimpleNamespace(social=lambda w: False, has={})
    for n in range(1, 2100, 3):
        words = {"w%03d" % i: word("w%03d" % i, i + 1, 2000 - 10 * i) for i in range(119)}
        words["last"] = word("last", 120, 1)          # the corpus barely has it: past the list's end
        words["split"] = word("split", None, n)
        wordpack._Builder.corpus_rank(fake, words, {"split"})
        me.look.eq(words["last"].freq, None)
        me.look.ok(words["split"].freq is None or words["split"].freq > 0, n)


@test("the pack: a form that is only an affix's page is no word")
@on(WhichWord)
def _(t, me):
    rows = [("Lui è il mio ex da anni.", "He has been my ex for years."),
            ("La sua ex vive a Roma.", "His ex lives in Rome."),
            ("Ho visto il tuo ex ieri.", "I saw your ex yesterday.")]
    me.corpus("it", "en", rows + CANE + FILLER_IT)
    me.dictionary("it", ITALIAN_DICT + [(70, "ex-", "prefix", "former", [])])
    b = me.loaded("it")
    me.look.has("ex", b.not_words)
    me.look.lacks("ex", b.form_key)
    me.look.lacks("ex", b.peeled)


@test("the pack: a form in another script is no word and counts as a name")
@on(WhichWord)
def _(t, me):
    rows = [("Lui dice привет ogni mattina.", "He says hello every morning."),
            ("Lei ha scritto привет sul foglio.", "She wrote hello on the sheet."),
            ("Il bambino dice привет a tutti.", "The child says hello to everyone.")]
    me.corpus("it", "en", rows + CANE + FILLER_IT)
    b = me.loaded("it")                     # no dictionary: every form was a word
    me.look.lacks("привет", b.words)
    me.look.has("привет", b.names)
    me.look.eq(b.flevel["привет"], 0)
    me.dictionary("it", ITALIAN_DICT)
    b = me.loaded("it")
    me.look.lacks("привет", b.form_key)
    me.look.has("привет", b.names)


@test("the pack: a form with no letter is no word")
@on(WhichWord)
def _(t, me):
    # 24/7 and 9/11 have pages in the English dictionary (3.6); they are digits, not words to learn
    rows = [("Our store is open 24/7 for you.", "Il nostro negozio è aperto sempre per te."),
            ("The help line works 24/7 now.", "La linea di aiuto funziona sempre adesso."),
            ("Where were you on 9/11 then?", "Dov'eri l'11 settembre allora?")]
    me.corpus("en", "it", rows + [(e, i) for i, e in FILLER_IT])
    me.dictionary("en", [(1, "24/7", "adv", "all the time", []), (2, "9/11", "noun", "the attacks", [])])
    b = me.loaded("en", "it")
    me.look.eq({f for f in ("24/7", "9/11") if f in b.form_key}, set())
    me.look.has("24/7", b.names)


@test("the pack: an interjection is left out unless it is a social word")
@on(WhichWord)
def _(t, me):
    rows = [("Boh, non lo so.", "Dunno, I don't know."), ("Boh, chi lo sa?", "Who knows?"),
            ("Lui ha detto boh.", "He said dunno."),
            ("Ciao, come stai?", "Hello, how are you?"), ("Ciao a tutti!", "Hello everyone!"),
            ("Lei mi ha detto ciao.", "She said hello to me.")]
    me.corpus("it", "en", rows + CANE + FILLER_IT)
    me.dictionary("it", ITALIAN_DICT + [(80, "boh", "intj", "dunno, who knows", []),
                                          (81, "boh", "noun", "a shrug", []),
                                          (82, "ciao", "intj", "hello!/goodbye!", [])])
    b = me.loaded("it")
    me.look.lacks("boh", b.words)
    me.look.has("boh", b.names)
    me.look.eq(b.interjections, {"boh"})
    me.look.has("ciao", b.words)


@test("the pack: a social word stays whatever the gloss language")
@on(WhichWord)
def _(t, me):
    # 3.7: "read against the dictionary's English meaning whatever the gloss language": Spanish hola and
    # Catalan adeu glossed in French and in Italian stay; uf ("phew") goes as boh does
    cases = {("es", "fr"): ([("Hola, ¿cómo estás?", "Salut, comment vas-tu ?"), ("Hola a todos.", "Salut tout le monde."),
                             ("Ella me dijo hola.", "Elle m'a dit salut."), ("Uf, qué calor.", "Ouf, quelle chaleur."),
                             ("Uf, estoy cansado.", "Ouf, je suis fatigué."), ("Él dijo uf.", "Il a dit ouf."),
                             ("El perro duerme.", "Le chien dort."), ("El perro es grande.", "Le chien est grand.")],
                            [(1, "hola", "intj", "hello", []), (2, "uf", "intj", "phew", []),
                             (3, "perro", "noun", "dog", [])], "hola", "uf"),
             ("ca", "it"): ([("Adeu, fins demà.", "Ciao, a domani."), ("Adeu a tothom.", "Ciao a tutti."),
                             ("Em va dir adeu.", "Mi ha detto ciao."), ("Ui, quin fred.", "Uh, che freddo."),
                             ("Ui, estic cansat.", "Uh, sono stanco."), ("Ell va dir ui.", "Lui ha detto uh."),
                             ("El gos dorm.", "Il cane dorme."), ("El gos és gran.", "Il cane è grande.")],
                            [(1, "adeu", "intj", "goodbye", []), (2, "ui", "intj", "ouch, oops", []),
                             (3, "gos", "noun", "dog", [])], "adeu", "ui")}
    for (code, gloss), (rows, entries, social, other) in cases.items():
        with me.look.sub(code + "-" + gloss):
            me.tearDown()
            me.setUp()
            me.corpus(code, gloss, rows)
            me.dictionary(code, entries)
            b = me.loaded(code, gloss)
            me.look.has(social, b.words)
            me.look.lacks(other, b.words)
            me.look.eq(b.interjections, {other})


@test("the pack: in an english pack the word itself is read and a title stays")
@on(WhichWord)
def _(t, me):
    # 3.7: hello stays by its own spelling; uh, hmm and wow go; titles (Dr, Miss, Major) stay
    rows = [("Hello, how are you?", "Ciao, come stai?"), ("Hello everyone!", "Ciao a tutti!"),
            ("She said hello to me.", "Mi ha detto ciao."),
            ("Uh, I don't know.", "Ehm, non lo so."), ("Uh, wait a moment.", "Ehm, aspetta un momento."),
            ("Hmm, let me think.", "Mmm, fammi pensare."), ("Hmm, that is strange.", "Mmm, è strano."),
            ("Wow, what a view!", "Wow, che vista!"), ("Wow, that is big.", "Wow, è grande."),
            ("Dr Smith is at the hospital.", "Il dottor Smith è in ospedale."),
            ("Ask Dr Brown about it.", "Chiedi al dottor Brown."), ("The Dr is busy today.", "Il dottore è occupato oggi."),
            ("Miss Jones teaches music.", "La signorina Jones insegna musica."),
            ("Good morning, Miss Lee.", "Buongiorno, signorina Lee."), ("Excuse me, Miss.", "Mi scusi, signorina."),
            ("Major Brown is here.", "Il maggiore Brown è qui."), ("The Major gave an order.", "Il maggiore diede un ordine."),
            ("Yes, Major.", "Sì, maggiore.")]
    me.corpus("en", "it", rows + [(e, i) for i, e in FILLER_IT])
    me.dictionary("en", [(1, "hello", "intj", "A greeting.", []), (2, "uh", "intj", "Expression of hesitation.", []),
                           (3, "hmm", "intj", "Expression of thought.", []), (4, "wow", "intj", "Expression of wonder.", []),
                           (5, "Dr", "noun", "Abbreviation of doctor: a title.", []),
                           (6, "Miss", "noun", "A title for an unmarried woman.", []),
                           (7, "major", "noun", "A military rank.", ["Major"])])
    b = me.loaded("en", "it")
    me.look.has("hello", b.words)
    me.look.eq(b.interjections, {"uh", "hmm", "wow"})
    for k in ("dr", "miss", "major"):
        me.look.has(k, b.words)


@test("the pack: a basic concept's word deeper down is moved to the end of level 2")
@on(WhichWord)
def _(t, me):
    # with levels of two words, largo ("wide", a basic concept) is the corpus's seventh word: it moves to
    # level 2's end, and the word it displaces opens level 3
    words = ["casa", "gatto", "pane", "tavolo", "porta", "vino", "largo", "sedia"]
    rows = []
    for i, w in enumerate(words):
        rows += [("Il %s è qui %d." % (w, j), "The %s is here." % w) for j in range(20 - 2 * i)]
    me.corpus("it", "en", rows)
    me.dictionary("it", [(i + 1, w, "noun" if w != "largo" else "adj",
                            {"largo": "wide, broad"}.get(w, "thing %d" % i), [])
                           for i, w in enumerate(words)])
    with patch.object(wordpack, "BAND_EDGES", (2, 4, 6, 8, 10)):
        b = me.loaded("it")
        order = sorted(b.words.values(), key=lambda w: w.rank)
        me.look.eq(b.core_moved, ["largo"])
        me.look.eq((b.words["largo"].rank, b.words["largo"].level), (4, 2))
        me.look.eq(sum(1 for w in order if w.level == 2), 2)
        me.look.eq(b.words["pane"].level, 2)
        me.look.eq((b.words["tavolo"].rank, b.words["tavolo"].level), (5, 3))


@test("the pack: a noun at level 2 does not stand for a verb concept")
@on(WhichWord)
def _(t, me):
    # nuoto "swimming" at level 2 is no word for "to swim": nuotare still moves up
    words = ["casa", "gatto", "nuoto", "tavolo", "porta", "vino", "nuotare", "sedia"]
    rows = []
    for i, w in enumerate(words):
        rows += [("Il %s è qui %d." % (w, j), "The %s is here." % w) for j in range(20 - 2 * i)]
    me.corpus("it", "en", rows)
    senses = {"nuoto": "swimming", "nuotare": "to swim"}
    me.dictionary("it", [(i + 1, w, "verb" if w == "nuotare" else "noun", senses.get(w, "thing %d" % i), [])
                           for i, w in enumerate(words)])
    with patch.object(wordpack, "BAND_EDGES", (2, 4, 6, 8, 10)):
        b = me.loaded("it")
        me.look.eq(b.core_moved, ["nuotare"])


@test("the pack: a basic concept's word at level 2 is not displaced by one moved up")
@on(WhichWord)
def _(t, me):
    # tavolo stands for "mountain" here and ends level 2: largo moving up displaces pane, not it
    words = ["casa", "gatto", "pane", "tavolo", "porta", "vino", "largo", "sedia"]
    rows = []
    for i, w in enumerate(words):
        rows += [("Il %s è qui %d." % (w, j), "The %s is here." % w) for j in range(20 - 2 * i)]
    me.corpus("it", "en", rows)
    senses = {"largo": "wide, broad", "tavolo": "mountain"}
    me.dictionary("it", [(i + 1, w, "noun" if w != "largo" else "adj", senses.get(w, "thing %d" % i), [])
                           for i, w in enumerate(words)])
    with patch.object(wordpack, "BAND_EDGES", (2, 4, 6, 8, 10)):
        b = me.loaded("it")
        me.look.eq(b.core_moved, ["largo"])
        me.look.eq([(k, b.words[k].level) for k in ("tavolo", "largo", "pane")], [("tavolo", 2), ("largo", 2), ("pane", 3)])


# SENTENCES NOBODY TRANSLATED (lane D, the improvements' 5.2)
SOLO_DICT = [
    (1, "il", "article", "the", ["la", "lo", "le"]), (2, "essere", "verb", "to be", ["è", "sono"]),
    (3, "forno", "noun", "oven", ["forni"]), (4, "nonna", "noun", "grandmother", []),
    (5, "vecchio", "adj", "old", ["vecchia", "vecchie"]), (6, "molto", "adv", "very", []),
    (7, "caldo", "adj", "hot", ["calda"]), (8, "adesso", "adv", "now", []),
    (9, "mettere", "verb", "to put", ["metto"]), (10, "torta", "noun", "cake", []),
    (11, "nel", "prep", "in the", []), (12, "della", "prep", "of the", ["del"]),
    (13, "e", "conj", "and", []), (14, "pronto", "adj", "ready", ["pronta"]),
    (15, "questo", "pron", "this", ["questa"]), (16, "non", "adv", "not", []),
    (17, "funzionare", "verb", "to work", ["funziona"]), (18, "riva", "noun", "shore\nbank", []),
    (19, "fiume", "noun", "river", []), (20, "bello", "adj", "beautiful", ["bella"]),
    (21, "chiesa", "noun", "church", ["chiese"]), (22, "chiedere", "verb", "to ask", ["chiese"]),
    (23, "cane", "noun", "dog", ["cani"]), (24, "grande", "adj", "big", []),
    (25, "sulla", "prep", "on the", []), (26, "Roma", "name", "Rome", []),
]
SOLO_PAIRS = [
    ("Il forno è molto caldo adesso.", "The oven is very hot now."),
    ("La riva del fiume è bella.", "The bank of the river is beautiful."),
    ("La chiesa è vecchia e bella.", "The church is old and beautiful."),
    ("Le chiese di Roma sono belle.", "The churches of Rome are beautiful."),
    ("Il gatto è nel giardino adesso.", "The cat is in the garden now."),
    ("Il cane è vecchio e molto bello.", "The dog is old and very beautiful."),
    ("Il cane della nonna è grande.", "Grandmother's dog is big."),
    ("Questo cane non è molto grande.", "This dog is not very big."),
    ("La nonna è molto vecchia adesso.", "Grandmother is very old now."),
    ("La torta è pronta adesso.", "The cake is ready now."),
    ("Questa torta è molto bella.", "This cake is very beautiful."),
] + FILLER_IT


class Solo(W.Tree):
    """Sentences a person wrote that nobody translated (source 5): read only for a word short of three,
    held to the rules of any sentence, a native speaker's preferred, and sorted by the sense rule."""

    def tearDown(self):
        wordpack.TRACE = None
        super().tearDown()

    def build_solo(self, solos=SOLOS, **kw):
        import collections
        self.corpus("it", "en", SOLO_PAIRS, numbers=False, solos=solos)
        self.dictionary("it", SOLO_DICT)
        wordpack.TRACE = collections.defaultdict(collections.Counter)
        with patch.object(wordpack, "GRAMMAR_RANK", 0):
            return self.build(**kw)

    # 6.8, source 5's three groups: Tatoeba's (1), then Common Voice's (2), then the treebanks' (3).  The
    # later groups' sentences here are the best scored (short, every word common, no harder word), so only
    # the order of the groups puts them after Tatoeba's
    CV = {"src": "La torta della nonna è nel forno.", "coll": "commonvoice", "grp": 2, "ref": "cv:one",
          "licence": "CC0 1.0"}

    UD = {"src": "Il forno del cane è grande.", "coll": "treebank", "grp": 3, "ref": "ud:it_isdt:7",
          "licence": "CC BY-NC-SA 3.0", "ana": json.dumps([["forno", "forno", "NOUN"]])}


@test("the pack: a word short of three takes them after its translated ones")
@on(Solo)
def _(t, me):
    c = me.build_solo()
    got = me.sents(c, "forno")
    me.look.eq([s["source"] for s in got], [1, 5, 5, 5], [s["src"] for s in got])
    solo = got[1:]
    me.look.eq({s["ref"] for s in solo}, {"solo:7001", "solo:7002", "solo:7003"})
    for s in solo:
        me.look.eq((s["dst"], s["hit"], s["whole"]), ("", "", 0))
        me.look.eq(s["src"][s["at"]:s["at"] + s["len"]], s["form"])
        me.look.eq(s["level"], c.execute("SELECT level FROM word WHERE key='forno'").fetchone()[0])
    o = json.loads(solo[0]["origin"])
    me.look.eq((o["source"], o["collection"], o["group"], o["licence"], o["sense"]), ("solo", "tatoeba", 1, "CC BY 2.0 FR", "one"))
    me.look.eq(o["tatoeba"], [{"no": 7001, "by": "lucia", "lang": "it"}])
    me.look.ok(o["native"])
    # a native speaker's first: the same score but for the author (7001 and 7003 are alike in length)
    me.look.eq(solo[0]["ref"], "solo:7001")
    me.look.lacks("native", json.loads(solo[2]["origin"]))
    has = wordpack.about("it", "en")["has"]
    me.look.ok(has["solo"])
    me.look.eq(has["used"]["solo"], len(c.execute("SELECT 1 FROM sent WHERE source=5").fetchall()))
    keys = {k for (k,) in c.execute("SELECT key FROM sent WHERE source = 5")}
    me.look.ok({"forno", "riva"} <= keys, keys)
    me.look.eq(has["solo_words"], len(keys))


@test("the pack: one meaning goes to that meaning several stay unsorted")
@on(Solo)
@patch.object(wordpack, "RULE_SOLO_CUE_FROM_DICT", False)
def _(t, me):
    c = me.build_solo()
    forno = [s for s in me.sents(c, "forno") if s["source"] == 5]
    # forno's one meaning, oven (its one translated sentence says it): every sentence nobody translated
    # is sorted to it, never left unsorted
    me.look.eq(c.execute("SELECT trans FROM trans WHERE key='forno' ORDER BY n DESC").fetchone()[0], "oven")
    me.look.eq([s["trans"] for s in forno], ["oven"] * len(forno))
    me.look.eq(len(forno), 3)
    riva = [s for s in me.sents(c, "riva") if s["source"] == 5]
    me.look.eq([(s["ref"], s["trans"], json.loads(s["origin"])["sense"]) for s in riva], [("solo:7007", "", "several")])


@test("the pack: the rules of any sentence hold")
@on(Solo)
def _(t, me):
    c = me.build_solo()
    refs = {s["ref"] for s in me.sents(c, "forno")}
    for no in (7004, 7005, 7006):
        me.look.lacks("solo:%d" % no, refs)
    why = wordpack.TRACE["forno"]
    me.look.eq(why["solo: a word not known"], 1, dict(why))
    me.look.ok(why["length"] >= 1, dict(why))
    me.look.ok(why["near-duplicate"] >= 1, dict(why))
    me.look.ok(set(why) <= set(wordpack.STEPS), dict(why))


@test("the pack: a word with three translated reads none")
@on(Solo)
def _(t, me):
    c = me.build_solo()
    me.look.eq({s["source"] for s in me.sents(c, "cane")}, {1})


@test("the pack: every other word is tapped for its meaning")
@on(Solo)
def _(t, me):
    # (a0.8.2's help, kept behind fixes.md 17's constant; tests/test_words_fixes_build.py Helps holds the new)
    with patch.object(wordpack, "RULE_SOLO_ONE_HELP", False):
        c = me.build_solo()
    s = next(s for s in me.sents(c, "forno") if s["ref"] == "solo:7001")
    hs = json.loads(s["help"])
    words = {s["src"][h["at"]:h["at"] + h["len"]]: h["gloss"] for h in hs}
    me.look.eq(words.get("nonna"), "grandmother", hs)
    me.look.eq(words.get("vecchio"), "old", hs)
    me.look.lacks("forno", words)


@test("the pack: a word only the dictionary knows is the one harder word glossed there")
@on(Solo)
def _(t, me):
    with patch.object(wordpack, "RULE_SOLO_ONE_HELP", False):
        c = me.build_solo()
    s = next(s for s in me.sents(c, "forno") if s["ref"] == "solo:7002")
    words = {s["src"][h["at"]:h["at"] + h["len"]]: h["gloss"] for h in json.loads(s["help"])}
    me.look.eq(words.get("Metto"), "to put", words)
    me.look.eq(words.get("torta"), "cake", words)


@test("the pack: a form another word shares needs someone to say whose")
@on(Solo)
@patch.object(wordpack, "RULE_SOLO_OWN_FORM", False)
def _(t, me):
    c = me.build_solo()
    me.look.lacks(5, {s["source"] for s in me.sents(c, "chiesa")})
    me.look.ok(wordpack.TRACE["chiesa"]["solo: a form another word shares"] >= 1)


@test("the pack: a collection's own analysis says whose")
@on(Solo)
@patch.object(wordpack, "RULE_SOLO_OWN_FORM", False)
def _(t, me):
    solos = [s for s in SOLOS if s[1] != 7008] + [
        {"src": "Le chiese sono molto vecchie.", "src_no": None, "coll": "treebank", "grp": 3,
         "ref": "ud:it_isdt:42", "licence": "CC BY-NC-SA 3.0",
         "credit": json.dumps({"credit": "Italian ISDT", "link": "https://example.org/isdt"}),
         "ana": json.dumps([["Le", "il", "DET"], ["chiese", "chiesa", "NOUN"]])}]
    c = me.build_solo(solos)
    got = [s for s in me.sents(c, "chiesa") if s["source"] == 5]
    me.look.eq([s["ref"] for s in got], ["ud:it_isdt:42"])
    o = json.loads(got[0]["origin"])
    me.look.eq((o["collection"], o["group"], o["licence"], o["credit"], o["link"]), ("treebank", 3, "CC BY-NC-SA 3.0", "Italian ISDT", "https://example.org/isdt"))
    me.look.lacks("tatoeba", o)
    # and a treebank's sentence the analysis gives to the other word is not chiesa's
    solos[-1] = dict(solos[-1], ana=json.dumps([["chiese", "chiedere", "VERB"]]))
    me.tearDown()
    me.setUp()
    c = me.build_solo(solos)
    me.look.lacks(5, {s["source"] for s in me.sents(c, "chiesa")})


@test("the pack: an earlier collection comes first")
@on(Solo)
def _(t, me):
    solos = [s for s in SOLOS if s[1] not in (7001, 7002, 7003, 7005, 7006)] + [
        {"src": "Il forno della nonna è vecchio.", "coll": "commonvoice", "grp": 2,
         "ref": "cv:abc", "licence": "CC0 1.0"},
        ("Il forno è caldo e la torta è pronta.", 7003, "", None)]
    c = me.build_solo(solos)
    got = [s["ref"] for s in me.sents(c, "forno") if s["source"] == 5]
    me.look.eq(got, ["solo:7003", "cv:abc"])


@test("the pack: the three groups of source five come in their order")
@on(Solo)
def _(t, me):
    tatoeba = [s for s in SOLOS if s[1] == 7002]           # a harder word, glossed by the dictionary
    c = me.build_solo([me.UD, me.CV] + tatoeba)
    got = [s["ref"] for s in me.sents(c, "forno") if s["source"] == 5]
    me.look.eq(got, ["solo:7002", "cv:one", "ud:it_isdt:7"])


@test("the pack: a later group never displaces an earlier one")
@on(Solo)
@patch.object(wordpack, "RULE_SOLO_CUE_FROM_DICT", False)
def _(t, me):
    # forno has one translated sentence and room for KEEP_PER_SENSE in its one meaning: Tatoeba's
    # sentences fill every place left, and Common Voice's and the treebank's, better scored, take none
    tatoeba = [s for s in SOLOS if s[1] in (7001, 7002, 7003)] + [
        ("Il forno della nonna è molto grande.", 7010, "lucia", 5),
        ("Questo forno non è molto caldo adesso.", 7011, "lucia", 5)]
    c = me.build_solo([me.UD, me.CV] + tatoeba)
    got = [s["ref"] for s in me.sents(c, "forno") if s["source"] == 5]
    places = wordpack.KEEP_PER_SENSE - sum(1 for s in me.sents(c, "forno") if s["source"] != 5)
    me.look.eq(len(got), places, got)
    me.look.ok(all(r.startswith("solo:") for r in got), got)
    # and with one Tatoeba sentence fewer than the places, the next group takes what is left
    me.tearDown()
    me.setUp()
    c = me.build_solo([me.UD, me.CV] + tatoeba[:places - 1])
    got = [s["ref"] for s in me.sents(c, "forno") if s["source"] == 5]
    me.look.eq(got[-1], "cv:one", got)
    me.look.lacks("ud:it_isdt:7", got)


@test("the pack: a corpus of format two has none")
@on(Solo)
def _(t, me):
    me.corpus("it", "en", SOLO_PAIRS, solos=None)
    me.dictionary("it", SOLO_DICT)
    with patch.object(wordpack, "GRAMMAR_RANK", 0):
        c = me.build()
    me.look.eq(bool(c.execute("SELECT 1 FROM sent WHERE source = 5").fetchall()), False)
    has = wordpack.about("it", "en")["has"]
    me.look.eq(bool(has["solo"]), False)
    me.look.eq(has["used"]["solo"], 0)


class Meanings(W.Tree):
    """Workstream 4 of the improvements brief: the translation shown (4.1, 4.2) and 7.1's verbs."""

    def first(self, c, key):
        return c.execute("SELECT shown, dict_sense FROM trans WHERE key = ? ORDER BY rowid LIMIT 1",
                         (key,)).fetchone()

    def english_words(self, rows, entries, forms=()):
        self.corpus("en", "fa", rows)
        self.dictionary("en", entries)
        if forms:
            d = sqlite3.connect(lookup.path_for("en"))
            d.executemany("INSERT INTO form (form, entry_id, note) VALUES (?,?,?)", forms)
            d.commit()
            d.close()

    THINGS = (("un cane", "one dog", "a dog"), ("un libro", "one book", "a book"), ("una mela", "one apple", "an apple"),
              ("un gatto", "one cat", "a cat"), ("una sedia", "one chair", "a chair"),
              ("un amico", "one friend", "a friend"), ("una casa", "one house", "a house"),
              ("un fratello", "one brother", "a brother"))

    VERBS = (("Vedo", "I see"), ("Voglio", "I want"), ("Compro", "I buy"), ("Cerco", "I look for"),
             ("Disegno", "I draw"), ("Conosco", "I know"), ("Trovo", "I find"), ("Aspetto", "I wait for"))


@test("the pack: a closed class word is shown by its dictionary gloss")
@on(Meanings)
@OLD_SORTER
def _(t, me):
    # 4.1: e is "and", a word every English sentence has, so the corpus never names it; what it named
    # led (German und "between", Persian و "number").  Here every sentence of e says "number" too
    rows = [("Il numero %s e il numero %s." % (a, b), "Number %s and number %s." % (x, y))
            for a, b, x, y in (("uno", "due", "one", "two"), ("tre", "quattro", "three", "four"),
                               ("cinque", "sei", "five", "six"), ("sette", "otto", "seven", "eight"))]
    me.corpus("it", "en", rows + FILLER_IT + CANE)
    me.dictionary("it", ITALIAN_DICT + [(40, "e", "conj", "and\nused to join two numbers: plus", [])])
    c = me.build()
    me.look.eq(c.execute("SELECT gloss FROM word WHERE key='e'").fetchone()[0], "and")
    shown, sense = me.first(c, "e")
    me.look.eq(shown, "and")
    me.look.ok(sense >= 0)                 # the dictionary names it
    import wordgen
    me.look.eq(wordgen._trans(c, "e")[0]["shown"], "and")


@test("the pack: a heading line is no gloss and a function word's gloss follows its colon")
@on(Meanings)
def _(t, me):
    # Persian و: "expressing two elements to be taken together or in addition to each other:" heads
    # the lines under it, and "connecting words to each other: and" is "and"
    b = wordpack._Builder.__new__(wordpack._Builder)
    b.line_tier = {}
    senses = [(0, "expressing two elements to be taken together or in addition to each other:"),
              (1, "connecting words to each other: and"), (2, "combining numbers in addition: plus")]
    me.look.eq(b.first_gloss(senses, closed=True), "and")
    me.look.eq(b.first_gloss(senses), "connecting words to each other: and")
    # a content word's explanation after the colon is kept whole
    me.look.eq(b.first_gloss([(0, "water: one of the five classical elements")], closed=True), "water: one of the five classical elements")


@test("the pack: a form takes the tables of its base word")
@on(Meanings)
def _(t, me):
    # 4.2: "is" has a page of its own and no table; be's table names بودن
    rows = [("The dog is in the garden.", "سگ در باغ است."), ("My father is at home.", "پدرم در خانه است."),
            ("The book is on the table.", "کتاب روی میز است."), ("It is very cold today.", "امروز خیلی سرد است."),
            ("I want to be a doctor.", "می‌خواهم دکتر بشوم.")]
    me.english_words(rows, [(1, "be", "verb", "To exist", []),
                              (2, "is", "verb", "Used in phrases with existential there", []),
                              (3, "i", "num", "The Roman numeral one", []),
                              (4, "dog", "noun", "A mammal", [])],
                       forms=[("is", 1, "present singular third-person"), ("is", 3, "plural")])
    add_tables(lookup.path_for("en"), [(1, 0, 0, "exist", "fa", "بودن"), (3, 0, 0, "numeral", "fa", "یک"),
                                       (4, 0, 0, "animal", "fa", "سگ")])
    c = me.build("en", "fa")
    me.look.eq(c.execute("SELECT gloss FROM word WHERE key='is'").fetchone()[0], "بودن")


@test("the pack: the gloss language's own dictionary read backwards")
@on(Meanings)
def _(t, me):
    # 4.2: no table names a Persian "he"; the Persian dictionary glosses او and وی "she, he", وی being
    # the commoner by the Persian list; نر "male, he-goat" is no "he"
    rows = [("He is my friend.", "او دوست من است."), ("He works at home.", "او در خانه کار می‌کند."),
            ("He has a dog.", "او یک سگ دارد."), ("The dog is big.", "سگ بزرگ است.")]
    me.english_words(rows, [(1, "he", "pron", "A male person", []), (4, "dog", "noun", "A mammal", [])])
    add_tables(lookup.path_for("en"), [(4, 0, 0, "animal", "fa", "سگ")])
    me.dictionary("fa", [(1, "او", "pron", "she, he, they (third person)", []),
                           (2, "وی", "pron", "she, he", []),
                           (3, "نر", "adj", "male, he-goat", []),
                           (4, "هه", "noun", "he (a letter)", [])])
    with open(os.path.join(me.dirs["corpus"], "fa.freq.txt"), "w", encoding="utf-8") as f:
        f.write("وی\nاو\n")
    c = me.build("en", "fa")
    me.look.eq(c.execute("SELECT gloss FROM word WHERE key='he'").fetchone()[0], "وی, او")
    me.look.eq(me.first(c, "he")[0], "او")          # the one its sentences say
    me.look.eq(wordpack.about("en", "fa")["has"]["backward_glosses"], 1)


@test("the pack: a gloss no sentence writes does not lead where they write another")
@on(Meanings)
@OLD_SORTER
def _(t, me):
    # en-fa just: عادل "righteous" led with no sentence, where eleven said فقط.  Here solo's
    # dictionary line is "alone, lonely" and every sentence says "only"
    rows = [("%s solo %s." % (v, it), "%s only %s." % (e, en)) for (v, e), (it, en, _a) in zip(me.VERBS, me.THINGS)]
    me.corpus("it", "en", rows + FILLER_IT + CANE)
    me.dictionary("it", ITALIAN_DICT + [(40, "solo", "adj", "alone, lonely", [])])
    c = me.build()
    me.look.eq(me.first(c, "solo")[0], "only")


@test("the pack: a translation of a few of the sentences does not displace the gloss")
@on(Meanings)
def _(t, me):
    # en-de is: "tun" in 6 of its 32 sentences did not make werden give up the lead; a third of them must
    # write another translation (GLOSS_YIELDS_SHARE).  Here three of ten write "merely"
    rows = [("Io vedo solo un cane nel parco.", "I merely see a dog in the park."),
            ("Io leggo solo un libro alla settimana.", "I merely read one book a week."),
            ("Lei canta sempre da sola nella stanza.", "She always sings in the room with nobody."),
            ("Io compro solo una mela al mercato.", "I merely buy an apple at the market."),
            ("Io vivo da solo in questa casa adesso.", "I live by myself in this house now."),
            ("Mio padre viaggia sempre solo in treno.", "My father always travels unaccompanied by train."),
            ("Io mangio solo la sera dopo il lavoro.", "I eat on my own in the evening after work."),
            ("Lui è un uomo solo e molto triste.", "He is a solitary and very sad man."),
            ("Mia sorella lavora da sola in ufficio.", "My sister works independently in the office."),
            ("Il bambino gioca solo nel giardino oggi.", "The child plays without company in the garden today.")]
    me.corpus("it", "en", rows + FILLER_IT + CANE)
    me.dictionary("it", ITALIAN_DICT + [(40, "solo", "adj", "alone, lonely", ["sola"])])
    c = me.build()
    me.look.eq(me.first(c, "solo")[0], "alone")


@test("the pack: a gloss no sentence writes gives way to another of the dictionary's senses they write")
@on(Meanings)
def _(t, me):
    # en-ja go: the gloss was 鳴く (an animal's cry), in none of its sentences; 行く, the dictionary's too,
    # in three.  Here "alone, lonely" is in none of solo's sentences and "only" in two of eleven
    rows = [("Io vedo solo un cane nel parco.", "I see only a dog in the park."),
            ("Io leggo solo un libro alla settimana.", "I read only one book a week."),
            ("Io vivo da solo in questa casa adesso.", "I live by myself in this house now."),
            ("Mio padre viaggia sempre solo in treno.", "My father always travels unaccompanied by train."),
            ("Io mangio solo la sera dopo il lavoro.", "I eat on my own in the evening after work."),
            ("Lui è un uomo solo e molto triste.", "He is a solitary and very sad man."),
            ("Mia sorella lavora da sola in ufficio.", "My sister works independently in the office."),
            ("Il bambino gioca solo nel giardino oggi.", "The child plays without company in the garden today."),
            ("Lei canta sempre da sola nella stanza.", "She always sings in the room with nobody."),
            ("Il vecchio cammina solo per la strada.", "The old man walks unescorted along the road."),
            ("Mio nonno pesca solo sul fiume.", "My grandfather fishes by himself on the river.")]
    me.corpus("it", "en", rows + FILLER_IT + CANE)
    me.dictionary("it", ITALIAN_DICT + [(40, "solo", "adj", "alone, lonely\nonly", ["sola"])])
    c = me.build()
    me.look.eq(c.execute("SELECT gloss FROM word WHERE key='solo'").fetchone()[0], "alone, lonely")
    shown, sense = me.first(c, "solo")
    me.look.eq((shown, sense >= 0), ("only", True))


@test("the pack: a meaning the dictionary names and most sentences write keeps the lead")
@on(Meanings)
def _(t, me):
    # under GRAMMAR_RANK, the gloss leads where the sentences are split; where more than half write
    # another of the dictionary's senses, and twice as many as write the gloss, that one leads
    rows = [("%s solo %s." % (v, it), "%s only %s." % (e, en)) for (v, e), (it, en, _a) in zip(me.VERBS, me.THINGS)]
    rows += [("Sono solo a casa %s." % d, "I am alone at home %s." % e) for d, e in (
        ("oggi", "today"), ("stasera", "tonight"), ("domani", "tomorrow"))]
    me.corpus("it", "en", rows + FILLER_IT + CANE)
    me.dictionary("it", ITALIAN_DICT + [(40, "solo", "adj", "alone, lonely\nonly", [])])
    c = me.build()
    me.look.eq(c.execute("SELECT gloss FROM word WHERE key='solo'").fetchone()[0], "alone, lonely")
    shown, sense = me.first(c, "solo")
    me.look.eq((shown, sense >= 0), ("only", True))


@test("the pack: a closed class word's gloss after its colon may be longer than the explanation")
@on(Meanings)
@OLD_SORTER
def _(t, me):
    # Arabic من: "having partitive effect: of, some of, parts of, one of" is "of"; the list after the
    # colon is longer than the words before it, so the whole line was the gloss and "some of" led
    rows = [("Penso che %s sia qui." % it, "I think that %s is here." % en) for it, en in (
        ("Tom", "Tom"), ("il cane", "the dog"), ("mio padre", "my father"), ("la ragazza", "the girl"))]
    me.corpus("it", "en", rows + FILLER_IT + CANE)
    me.dictionary("it", ITALIAN_DICT + [(40, "che", "conj", "relative: that, which, who", [])])
    c = me.build()
    me.look.eq(c.execute("SELECT gloss FROM word WHERE key='che'").fetchone()[0], "that, which, who")
    me.look.eq(me.first(c, "che")[0], "that")


@test("the pack: the gloss counts the sentences sorted under it not every one that holds it")
@on(Meanings)
def _(t, me):
    # en-de me: the gloss ich had 8 sentences, mir (the dictionary's too) 24; 13 hold an "ich", the
    # subject's, and twice 13 is more than 24, so ich led.  Counted by what is sorted under it, mir leads
    import languages
    import wordsense
    b = wordpack._Builder.__new__(wordpack._Builder)
    b.ws, b.gx = wordsense, wordsense.GlossIndex("en")
    b.G = languages.get_or_default("en")
    it, i = wordsense.Translation("me", 1), wordsense.Translation("i", 0)
    cands = ([{"dst": "He sees me every day %d." % k, "trans": "me"} for k in range(6)] +
             [{"dst": "I think he sees me %d." % k, "trans": "me"} for k in range(3)] +
             [{"dst": "I am here %d." % k, "trans": "i"} for k in range(2)])
    trs, lead = b.lead_with_gloss("I", [(0, "I"), (1, "me")], [it, i], cands)
    me.look.ok(lead is it)
    me.look.eq([t.trans for t in trs], ["me", "i"])


@test("the pack: a leading gloss is found in the sentences by its forms")
@on(Meanings)
@OLD_SORTER
def _(t, me):
    # en-it is: the gloss essere is in no Italian sentence, which say "è"; counted by the forms the Italian
    # dictionary gives essere, it holds them, where "fare" (fa freddo, "it is cold") had led
    rows = [("The dog is big.", "Il cane è grande."), ("My house is near.", "La mia casa è vicina."),
            ("The book is red.", "Il libro è rosso."), ("It is cold today.", "Oggi fa freddo."),
            ("It is hot here.", "Qui fa caldo."), ("The dog is old.", "Il cane è vecchio.")]
    me.corpus("en", "it", rows)
    me.dictionary("en", [(1, "be", "verb", "To exist", []), (2, "is", "verb", "Used in phrases", []),
                           (4, "dog", "noun", "A mammal", [])])
    d = sqlite3.connect(lookup.path_for("en"))
    d.execute("INSERT INTO form (form, entry_id, note) VALUES ('is', 1, 'present singular third-person')")
    d.commit()
    d.close()
    add_tables(lookup.path_for("en"), [(1, 0, 0, "exist", "it", "essere"), (1, 1, 0, "weather", "it", "fare"),
                                       (4, 0, 0, "animal", "it", "cane")])
    me.dictionary("it", [(1, "essere", "verb", "to be", ["è", "sono", "era"]),
                           (2, "fare", "verb", "to do, make", ["fa", "faccio"]), (3, "cane", "noun", "dog", [])])
    c = me.build("en", "it")
    me.look.eq(tuple(c.execute("SELECT shown, n FROM trans WHERE key='is' ORDER BY rowid LIMIT 1").fetchone()), ("essere", 4))


@test("the pack: a spelling is no base word and one letter is read backwards only as written")
@on(Meanings)
def _(t, me):
    # en-fa d ("I d" stands for a sentence cut at its apostrophe): Wiktionary files d as a
    # "pronunciation-spelling" of the (این), and the Persian ر is
    # the note "D"; neither is a meaning of d
    rows = [("I d like some tea.", "من چای می‌خواهم."), ("You d better go home.", "بهتر است به خانه بروی."),
            ("He d never seen a dog.", "او هرگز سگ ندیده بود."), ("The dog is big.", "سگ بزرگ است.")]
    me.english_words(rows, [(1, "the", "article", "The definite article", []),
                              (2, "d", "num", "The fourth numeral symbol", []),
                              (3, "D", "noun", "A grade better than failure", []),
                              (4, "dog", "noun", "A mammal", [])],
                       forms=[("d", 1, "pronunciation-spelling spelling")])
    add_tables(lookup.path_for("en"), [(1, 0, 0, "definite", "fa", "این"), (4, 0, 0, "animal", "fa", "سگ")])
    me.dictionary("fa", [(1, "ر", "noun", "D, Re (the second note)", []), (2, "سگ", "noun", "dog", [])])
    c = me.build("en", "fa")
    # since 2.3 of the after-second-evaluation brief d is no word at all: a numeral's page for one letter
    # heads none, and the spelling's page (the) does not take it either
    me.look.eq(c.execute("SELECT 1 FROM word WHERE key='d'").fetchone(), None)
    me.look.eq([r[0] for r in c.execute("SELECT gloss FROM word WHERE key='the'")], [])
    me.look.eq(me.first(c, "d"), None)


@test("the pack: a verb takes no pictogram from a keyword arasaac does not type")
@on(Meanings)
@patch.object(wordpack, "RULE_PICT_EN_PLAIN_NOUN", False)
def _(t, me):
    # 7.1: through English, a verb's picture is one ARASAAC files as a verb; an untyped keyword
    # (13 in the English list of 2026-12-03) passes for a noun only
    me.corpus("it", "en", CANE + FILLER_IT + [
        ("Tom corre nel parco ogni mattina presto.", "Tom runs in the park every morning early."),
        ("Mio fratello corre molto veloce oggi.", "My brother runs very fast today.")])
    me.dictionary("it", ITALIAN_DICT + [(20, "correre", "verb", "to run", ["corre"])])
    with open(os.path.join(me.dirs["arasaac"], "index.en.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 1, "locale": "en", "words": {"10": [{"k": "dog"}], "50": [{"k": "run"}]}}, f)
    with open(os.path.join(me.dirs["arasaac"], "pictograms.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 1, "pictograms": {"10": {"f": 0}, "50": {"f": 0}}}, f)
    c = me.build()
    got = {k: [p for (p,) in c.execute("SELECT pid FROM pict WHERE key = ?", (k,))] for k in ("cane", "correre")}
    me.look.eq(got, {"cane": [10], "correre": []})


@test("the pack: a verb takes the pictogram arasaac files as a verb")
@on(Meanings)
@patch.object(wordpack, "RULE_PICT_EN_PLAIN_NOUN", False)
def _(t, me):
    # 7.1, the other side: the same verb, its English keyword typed a verb (3), takes the picture
    me.corpus("it", "en", CANE + FILLER_IT + [
        ("Tom corre nel parco ogni mattina presto.", "Tom runs in the park every morning early."),
        ("Mio fratello corre molto veloce oggi.", "My brother runs very fast today.")])
    me.dictionary("it", ITALIAN_DICT + [(20, "correre", "verb", "to run", ["corre"])])
    with open(os.path.join(me.dirs["arasaac"], "index.en.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 1, "locale": "en", "words": {"10": [{"k": "dog"}], "50": [{"k": "run", "t": 3}],
                                                            "51": [{"k": "run", "t": 2}]}}, f)
    with open(os.path.join(me.dirs["arasaac"], "pictograms.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 1, "pictograms": {"10": {"f": 0}, "50": {"f": 0}, "51": {"f": 0}}}, f)
    c = me.build()
    got = {k: [p for (p,) in c.execute("SELECT pid FROM pict WHERE key = ?", (k,))] for k in ("cane", "correre")}
    me.look.eq(got, {"cane": [10], "correre": [50]})
        # the verb's, not the noun's (a run)


class SecondEvaluationFaults(W.Tree):
    """The after-second-evaluation brief, workstream 2: the two faults the evaluation found, each first
    reproduced on fixtures, and the named words still failing (2.3) where a rule had a gap."""

    def keys(self, c):
        return {k for (k,) in c.execute("SELECT key FROM word")}

    # -- 2.1: expressions of several words lost to a fixed budget --------------------------------------------
    # forty expressions of two common words, each in `many` sentences; the search reads the commonest first
    OTHERS = ["%s %s" % (a, b) for a in ("gatto", "cane", "libro", "treno", "mare") for b in
              ("rosso", "verde", "nero", "bianco", "grande", "piccolo", "vecchio", "nuovo")]

    def expression_build(self, many):
        rows = []
        for i, e in enumerate(self.OTHERS):
            a, b = e.split()
            rows += [("Il %s %s di Tom numero %d." % (a, b, n), "Tom's %s number %d." % (e, n))
                     for n in range(many)]
        # the expression asked about: its rarest word (via) is rarer than any of theirs, so it comes last
        rows += [("Tom diede via tutti i suoi vecchi libri.", "Tom gave away all his old books."),
                 ("Lei diede via la sua bicicletta rossa.", "She gave away her red bicycle."),
                 ("Mio nonno diede via la sua casa al mare.", "My grandfather gave away his house by the sea."),
                 ("Mia madre diede via i vestiti vecchi.", "My mother gave away the old clothes.")]
        self.corpus("it", "en", rows + FILLER_IT)
        self.dictionary("it", ITALIAN_DICT + [(100 + i, e, "noun", "a thing %d" % i, [])
                                              for i, e in enumerate(self.OTHERS)])
        # The search had one budget for every expression together (400,000 sentences, 300 an expression),
        # which CoVoST's pairs used up; since 2026-12-04 each expression has its own bound only.  A budget
        # for all of them, under any name, is reached only by a corpus far larger than a fixture, so what is
        # held here is what it would change: how many sentences this expression reads (`multi_read`) and
        # which it keeps do not move when the others have thirty times as many
        b = wordpack._Builder("it", "en", lambda *_a: None, None, None)
        b.run(wordpack.path_for("it", "en"))
        c = wordpack.open("it", "en")
        got = [s["dst"] for s in self.sents(c, "dare via")]
        row = c.execute("SELECT rank, level FROM word WHERE key = 'dare via'").fetchone()
        c.close()
        return got, row, b.multi_read


@test("the pack: an expression keeps its sentences however many the others have")
@on(SecondEvaluationFaults)
def _(t, me):
    few, rank_few, read_few = me.expression_build(1)
    me.tearDown()
    me.setUp()
    many, _rank, read_many = me.expression_build(30)
    me.look.eq(len(few), 4, few)
    me.look.eq(many, few)
    # the expression read the same sentences, and the others read more only by their own bound
    me.look.eq(read_many["dare via"], read_few["dare via"])
    me.look.eq(set(read_many), set(read_few))
    me.look.ok(sum(read_many.values()) > sum(read_few.values()))
    me.look.ok(all(n <= wordpack.MULTI_SAMPLE for n in read_many.values()), read_many)


@test("the pack: an expression reads a bounded number of sentences")
@on(SecondEvaluationFaults)
def _(t, me):
    # the cost stays bounded with no budget for all: each expression reads at most MULTI_SAMPLE sentences
    # of its rarest word, and fewer where they already found enough (MULTI_ENOUGH)
    rows = [("Il gatto rosso di Tom numero %d." % n, "Tom's red cat number %d." % n) for n in range(400)]
    me.corpus("it", "en", rows + FILLER_IT)
    me.dictionary("it", ITALIAN_DICT + [(100, "gatto rosso", "noun", "a red cat", [])])
    b = wordpack._Builder("it", "en", lambda *_a: None, None, None)
    b.run(wordpack.path_for("it", "en"))
    me.look.ok(b.multi_read["gatto rosso"] <= wordpack.MULTI_SAMPLE)
    me.look.ok(b.multi_read["gatto rosso"] < 400)
    c = wordpack.open("it", "en")
    me.after(c.close)
    me.look.ok(c.execute("SELECT nsent FROM word WHERE key = 'gatto rosso'").fetchone()[0] >= 3)


@test("the pack: a word with a content entry stays when its sentences name no meaning")
@on(SecondEvaluationFaults)
def _(t, me):
    # English come has a page as a preposition ("come Monday"); with CoVoST's colloquial Persian none
    # of its sentences was matched to a meaning, and the filter took the verb out of English in
    # Persian.  Here the translations name neither of its lines (no gloss-language dictionary, no
    # table): come stays.  upon, a preposition only, is still left out, its sentences as silent
    rows = [("Come here now.", "Vieni qui adesso."),
            ("Please come with me.", "Per favore vieni con me."),
            ("They come every day.", "Vengono ogni giorno."),
            ("Come and see the garden.", "Vieni a vedere il giardino."),
            ("Once upon a time there was a king.", "C'era una volta un re."),
            ("He put it upon the table.", "Lo mise sul tavolo."),
            ("Upon arrival call me.", "All'arrivo chiamami.")]
    me.corpus("en", "it", rows + [(e, i) for i, e in FILLER_IT])
    me.dictionary("en", [(1, "come", "verb", "To move nearer.", ["comes", "came"]),
                           (2, "come", "prep", "(informal) By the time of: come Monday", []),
                           (3, "upon", "prep", "On, on top of.", [])])
    c = me.build("en", "it")
    me.look.has("come", me.keys(c))
    me.look.lacks("upon", me.keys(c))


@test("the pack: the same holds for a word learned in another language")
@on(SecondEvaluationFaults)
def _(t, me):
    # every language: Italian dopo is a preposition ("after") and an adverb ("afterwards, later");
    # sentences whose translations say neither keep it; sopra, a preposition only, still goes
    rows = [("Ci vediamo dopo.", "See you then."),
            ("Dopo andiamo al mare.", "Then we go to the sea."),
            ("Lo faccio dopo, va bene?", "I will do it next, all right?"),
            ("Il gatto dorme sopra il letto.", "The cat sleeps on top of the bed."),
            ("Il libro è sopra il tavolo.", "The book is on top of the table."),
            ("La chiave è sopra la sedia.", "The key is on top of the chair.")]
    me.corpus("it", "en", rows + FILLER_IT)
    me.dictionary("it", ITALIAN_DICT + [(20, "dopo", "prep", "after", []),
                                          (21, "dopo", "adv", "afterwards, later", []),
                                          (22, "sopra", "prep", "above, over", [])])
    with patch.object(wordpack, "GRAMMAR_RANK", 0):
        c = me.build("it", "en")
    me.look.has("dopo", me.keys(c))
    me.look.lacks("sopra", me.keys(c))


class SecondEvaluationChecks(W.Tree):
    """The after-second-evaluation brief, 2.3: the named checks still failing at the evaluation's last stage,
    where a rule had a gap.  Each reproduced on fixtures (no pack is built from the real corpora)."""

    def keys(self, c):
        return {k for (k,) in c.execute("SELECT key FROM word")}

    def heads(self, c):
        return {h for (h,) in c.execute("SELECT head FROM word")}

    # -- a contraction's piece taught as a word (t, don, d, s, ll, ve, re, m) ---------------------------------
    EN_CONTRACTED = [
        ("I don’ t know the answer.", "Non so la risposta."),
        ("You don’ t like the cake.", "Non ti piace la torta."),
        ("We didn’ t see the dog.", "Non abbiamo visto il cane."),
        ("I don t want the book.", "Non voglio il libro."),            # CoVoST writes no apostrophe
        ("She’ d like a coffee.", "Vorrebbe un caffè."),
        ("I ' d go home now.", "Andrei a casa adesso."),
        ("They’ ll come tomorrow.", "Verranno domani."),
        ("We’ ve seen the dog.", "Abbiamo visto il cane."),
        ("You’ re my friend.", "Sei mio amico."),
        ("I’ m very tired.", "Sono molto stanco."),
        ("Tom’ s dog is big.", "Il cane di Tom è grande."),
        ("I can’ t swim.", "Non so nuotare."),
        ("I know the answer.", "So la risposta."),
        ("I can swim.", "So nuotare."),
        ("I know the dog.", "Conosco il cane."),
        ("You can see the dog.", "Puoi vedere il cane."),
        ("We’ l see the dog.", "Vedremo il cane."),                    # stand-ins for l and h (below)
        ("I can h’ see the dog.", "Posso vedere il cane.")]

    EN_CONTRACTIONS = [
        (1, "don't", "verb", "Do not.", []), (2, "didn't", "verb", "Did not.", []),
        (3, "can't", "verb", "Cannot.", []), (4, "you're", "contraction", "You are.", []),
        (5, "'d", "verb", "Would; had.", []), (6, "'ll", "verb", "Will, shall.", []),
        (7, "'ve", "verb", "Have.", []), (8, "'m", "verb", "Am.", []), (9, "'s", "verb", "Is; has.", []),
        (10, "don", "noun", "A university professor.", []), (11, "don", "verb", "To put on clothing.", []),
        (12, "t", "character", "The twentieth letter.", []), (13, "t", "num", "The twentieth numeral symbol.", []),
        (14, "d", "character", "The fourth letter.", []), (15, "d", "num", "The fourth numeral symbol.", []),
        (16, "m", "character", "The thirteenth letter.", []), (17, "m", "noun", "thousand", []),
        (18, "s", "character", "The nineteenth letter.", []), (19, "ll", "noun", "lines", []),
        (20, "re", "prep", "Regarding.", []), (21, "know", "verb", "To be certain of.", ["knows"]),
        (22, "i", "pron", "The speaker.", []), (23, "can", "verb", "To be able to.", []),
        (24, "dog", "noun", "A mammal.", ["dogs"]), (25, "didn", "noun", "A made-up page.", []),
        # a content page each, so that without the rule every piece would be a word of the pack (as t, d, l and
        # h were in English in Italian, from the symbols for tonne, penny, litre and hour); re's preposition
        # alone would leave it out as grammar
        (26, "t", "noun", "A tonne.", []), (27, "d", "noun", "A penny.", []), (28, "re", "noun", "A musical note.", []),
        (29, "l", "noun", "A litre.", []), (30, "h", "noun", "An hour.", []),
        (31, "s", "noun", "A second.", []), (32, "ve", "noun", "A made-up page.", []),
        # where the real data cut l and h off is not read in this round: an apostrophe's page of the
        # dictionary says that a piece is one ('l after a word, h' before one), as 'll and 've do
        (33, "'l", "verb", "Will (eye dialect).", []), (34, "h'", "particle", "A made-up elision.", [])]


@test("the pack: what a contraction is cut into is never a headword")
@on(SecondEvaluationChecks)
def _(t, me):
    # English in Italian taught t, don, d at levels 2-3 from Global Voices' "didn’ t" and CoVoST's "don t";
    # s, ll, ve, re, m with them.  i and can are cut off a contraction too, and are words of their own
    me.corpus("en", "it", me.EN_CONTRACTED + [(e, i) for i, e in FILLER_IT])
    me.dictionary("en", me.EN_CONTRACTIONS)
    c = me.build("en", "it")
    keys = me.keys(c)
    for k in ("don", "didn", "t", "d", "l", "h", "s", "ll", "ve", "re", "m"):
        me.look.lacks(k, keys)
    for k in ("i", "can", "know", "dog"):
        me.look.has(k, keys)


@test("the pack: without the rule every piece of the fixture would be a word")
@on(SecondEvaluationChecks)
@patch.object(wordpack, "RULE_NO_MEANING_FEW", False)
def _(t, me):
    # what makes the test above hold each piece: with contraction_pieces doing nothing, each is a word
    me.corpus("en", "it", me.EN_CONTRACTED + [(e, i) for i, e in FILLER_IT])
    me.dictionary("en", me.EN_CONTRACTIONS)
    with patch.object(wordpack._Builder, "contraction_pieces", lambda *_a: None):
        c = me.build("en", "it")
    keys = me.keys(c)
    me.look.eq({k for k in ("don", "didn", "t", "d", "l", "h", "s", "ll", "ve", "re", "m") if k not in keys}, set())


@test("the pack: an elided word's piece is no headword in another language")
@on(SecondEvaluationChecks)
def _(t, me):
    # every language: French qu’ (que before a vowel), written apart from its word, is no word to learn;
    # que itself, written whole, stays
    rows = [("Je pense qu’ il vient demain.", "I think he is coming tomorrow."),
            ("Il dit qu’ elle est malade.", "He says she is ill."),
            ("Je crois qu’ il pleut.", "I believe it is raining."),
            ("Je sais que tu viens.", "I know you are coming."),
            ("Il dit que le chien dort.", "He says the dog is sleeping."),
            ("Je pense que le chien mange.", "I think the dog is eating."),
            ("Le chien mange du pain.", "The dog eats bread."),
            ("Le chien dort dans le jardin.", "The dog sleeps in the garden.")]
    me.corpus("fr", "en", rows)
    me.dictionary("fr", [(1, "qu'", "conj", "that (before a vowel)", []),
                           (2, "qu", "conj", "that (before a vowel)", []),
                           (3, "que", "conj", "that", []), (4, "chien", "noun", "dog", []),
                           (5, "penser", "verb", "to think", ["pense"])])
    with patch.object(wordpack, "GRAMMAR_RANK", 0):
        c = me.build("fr", "en")
    me.look.lacks("qu", me.keys(c))
    me.look.has("que", me.keys(c))
    me.look.has("chien", me.keys(c))


@test("the pack: a form's list line ranks the word only where the corpus writes the form")
@on(SecondEvaluationChecks)
def _(t, me):
    # the subtitle list counts its captions: gasps (1,144th) and groans (1,314th) gave gasp and groan level 2,
    # where gasp's own line is the 5,808th (groan's, here, after it).  The corpus writes gasp more than gasps: gasps' line is not
    # gasp's.  walks, which the corpus writes more often than walk, still ranks walk
    filler = ["word%02d" % i for i in range(40)]
    rows = []
    for i, f in enumerate(filler):
        rows += [("%s %s." % (f, f), "%s." % f)] * (60 - i)
    rows += [("gasp gasp.", "gasp.")] * 4 + [("gasps gasps.", "gasps.")]
    rows += [("groan groan.", "groan.")] * 3 + [("groans groans.", "groans.")]
    rows += [("walks walks.", "walks.")] * 5 + [("walk walk.", "walk.")] * 2
    me.corpus("en", "it", rows)
    me.dictionary("en", [(1, "gasp", "verb", "To draw in the breath suddenly.", ["gasps", "gasped"]),
                           (2, "walk", "verb", "To move on the feet.", ["walks", "walked"]),
                           (3, "groan", "verb", "To make a low sound of pain.", ["groans", "groaned"])]
                    + [(10 + i, f, "noun", "a thing", []) for i, f in enumerate(filler)])
    lines = ["word00", "gasps", "walks", "groans"] + filler[1:] + ["walk", "gasp", "groan"]
    with open(os.path.join(me.dirs["corpus"], "en.freq.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    b = WhichWord.loaded(me, "en", "it")
    me.look.eq(b.words["walk"].freq, lines.index("walks") + 1)
    me.look.eq(b.words["gasp"].freq, lines.index("gasp") + 1)
    me.look.eq(b.words["groan"].freq, lines.index("groan") + 1)


@test("the pack: a name seldom in the middle of its sentences is told by its translations")
@on(SecondEvaluationChecks)
@patch.object(wordpack, "RULE_NO_MEANING_FEW", False)
def _(t, me):
    # English Scott has a name's page and a capitalised noun's (the stamp catalogue); two of its three
    # sentences start with it, so the capital mid-sentence cannot say; the translations keep it as it is
    rows = [("I don't know who Scott is.", "Non so chi sia Scott."),
            ("Scott was the first man to reach the pole.", "Scott è stato il primo uomo a raggiungere il polo."),
            ("Hey! Scott! Pay my bill!", "Ehi! Scott! Paga il mio conto!"),
            ("The dog is big.", "Il cane è grande."), ("The dog is old.", "Il cane è vecchio."),
            ("The dog sleeps.", "Il cane dorme.")]
    me.corpus("en", "it", rows)
    me.dictionary("en", [(1, "Scott", "name", "A surname.", []),
                           (2, "Scott", "noun", "The Scott catalogue of postage stamps.", []),
                           (3, "dog", "noun", "A mammal.", [])])
    c = me.build("en", "it")
    me.look.lacks("scott", me.keys(c))
    me.look.has("dog", me.keys(c))


@test("the pack: a german noun its translations write as a name is one with no name page")
@on(SecondEvaluationChecks)
def _(t, me):
    # German Molly has only a noun's page (the drug); every translation writes Molly with a capital, once
    # in the middle: a name.  Tennis, written so at a sentence's start in English too, is a word
    rows = [("Molly liest ein Buch.", "Molly is reading a book."),
            ("Molly hat eine große Uhr.", "Molly has a large clock."),
            ("Warum hasst er Molly?", "Why does he hate Molly?"),
            ("Tennis ist toll.", "Tennis is great."), ("Ich spiele gern Tennis.", "I like playing tennis."),
            ("Er spielt Tennis im Park.", "He plays tennis in the park."),
            ("Das Buch ist alt.", "The book is old."), ("Ich lese ein Buch.", "I read a book.")]
    me.corpus("de", "en", rows)
    me.dictionary("de", [(1, "Molly", "noun", "ecstasy, molly (the drug MDMA)", []),
                           (2, "Tennis", "noun", "tennis", []), (3, "Buch", "noun", "book", [])])
    c = me.build("de", "en")
    me.look.lacks("molly", me.keys(c))
    me.look.has("tennis", me.keys(c))
    me.look.has("buch", me.keys(c))


# -- heads that are no words: -gate, -2, n/t (Suffix is a German noun, a word: decided by the owner 2026-12-05) --
@test("the pack: an affix's spelling a head with no letter or a slash is never a head")
@on(SecondEvaluationChecks)
def _(t, me):
    rows = [("Will you take me to the gate?", "Mi porti al cancello?"),
            ("It is time to shut the gate.", "È ora di chiudere il cancello."),
            ("The gate is open.", "Il cancello è aperto."),
            ("Channel 2's news is late.", "Il telegiornale del canale 2 è in ritardo."),
            ("The 2s and the 3s are here.", "I 2 e i 3 sono qui."),
            ("The NT is big.", "Il NT è grande."), ("NT: can you talk?", "NT: puoi parlare?"),
            ("I live in the NT.", "Vivo nel NT.")]
    me.corpus("en", "it", rows + [(e, i) for i, e in FILLER_IT])
    me.dictionary("en", [(1, "-gate", "noun", "A scandal.", []), (2, "gate", "noun", "A door in a wall.", []),
                           (3, "-2", "noun", "A bad joke.", ["2's", "2s"]),
                           (4, "n/t", "noun", "No text.", ["nt", "NT"])])
    c = me.build("en", "it")
    heads = me.heads(c)
    me.look.has("gate", heads)
    me.look.eq(bool([h for h in heads if h[:1] == "-" or h[-1:] == "-" or "/" in h]), False, heads)
    me.look.eq(bool([h for h in heads if not any(ch.isalpha() for ch in h)]), False, heads)


@test("the pack: a word its translations say as an interjection is left out")
@on(SecondEvaluationChecks)
def _(t, me):
    # أوه has one page, a verb (to moan); its sentences say "Oh", which the English dictionary files as an
    # interjection: out, as the interjections are (3.7).  A word they translate as a word stays
    rows = [("أوه، هل كان الأمر كذلك؟", "Oh, was it so?"),
            ("أوه، لا، هذا لم يتم.", "Oh, no, that was not done."),
            ("أوه، من الرائع التفكير في الكتاب.", "Oh, it is glorious to think of the book."),
            ("أوه، أنا بخير.", "Oh, I am fine."),
            ("هذا الكتاب جديد.", "This book is new."), ("قرأت الكتاب أمس.", "I read the book yesterday."),
            ("الكتاب على الطاولة.", "The book is on the table.")]
    # (and sentences enough without "oh" that its four are plainly its own, as in a real corpus)
    rows += [("قرأ الولد الكتاب رقم %s." % n, "The boy read book number %s." % n)
             for n in ("واحد", "اثنان", "ثلاثة", "أربعة", "خمسة", "ستة", "سبعة", "ثمانية", "تسعة", "عشرة")]
    me.dictionary("en", [(1, "oh", "intj", "An expression of surprise.", []),
                           (2, "book", "noun", "A collection of sheets.", [])])
    me.corpus("ar", "en", rows)
    me.dictionary("ar", [(1, "أوه", "verb", "to moan, sigh", []), (2, "كتاب", "noun", "book", ["الكتاب"])])
    c = me.build("ar", "en")
    me.look.lacks("أوه", me.keys(c))
    me.look.has("كتاب", me.keys(c))


@test("the pack: a form of a word left out is not another word's")
@on(SecondEvaluationChecks)
def _(t, me):
    # S1 2.3 "German einen is no word's (a form of ein)": ein is an article, left out of every pack, and
    # einen is not the verb einen (to unite) instead.  Hindi खैर is ख़ैर's nuqtaless spelling, and ख़ैर is
    # first an interjection (well, anyway), left out (3.7): खैर is no word's, not the catechu tree's
    de = ([("Ich habe einen Hund.", "I have a dog."), ("Er kauft einen Hund.", "He buys a dog."),
           ("Wir sehen einen Hund.", "We see a dog."), ("Der Hund schläft.", "The dog sleeps."),
           ("Der Hund ist groß.", "The dog is big.")],
          [(1, "ein", "article", "a, an", ["einen", "eine", "einem"]),
           (2, "einen", "verb", "to unite", ["einte"]), (3, "Hund", "noun", "dog", [])], "einen", "Hund")
    hi = ([("खैर, कोई बात नहीं।", "Well, never mind."), ("खैर, चलो घर चलें।", "Anyway, let's go home."),
           ("खैर, अब बताओ।", "Well, now tell me."), ("खैर, मैं जाता हूँ।", "Anyway, I am going."),
           ("ख़ैर, अब बताओ।", "Well, now tell me."), ("यह घर बड़ा है।", "This house is big."),
           ("वह घर पर है।", "He is at home.")],
          [(1, "ख़ैर", "intj", "well, anyway", []), (2, "खैर", "noun", "nuqtaless form of ख़ैर", []),
           (3, "खैर", "noun", "catechu tree", []), (4, "घर", "noun", "house, home", [])], "खैर", "घर")
    for code, (rows, entries, form, kept) in (("de", de), ("hi", hi)):
        with me.look.sub(code):
            me.tearDown()
            me.setUp()
            me.corpus(code, "en", rows)
            me.dictionary(code, entries)
            with patch.object(wordpack, "GRAMMAR_RANK", 0):
                c = me.build(code, "en")
            me.look.eq([k for (k,) in c.execute("SELECT key FROM form WHERE form = ?", (form,))], [])
            me.look.has(kept.lower(), me.keys(c))


@test("the pack: a head written only in another script is no word")
@on(SecondEvaluationChecks)
def _(t, me):
    # Japanese AIDS and web head the katakana エイズ and ウェブ, which the dictionary gives as their spellings;
    # Tシャツ, a word of the language written with a Latin letter, stays
    me.dictionary("ja", [(1, "AIDS", "noun", "AIDS (acquired immune deficiency syndrome)", ["エイズ"]),
                           (2, "web", "noun", "the Internet", ["ウェブ"]),
                           (3, "Tシャツ", "noun", "a T-shirt", []), (4, "研究", "noun", "research", []),
                           (5, "私", "pron", "I", []), (6, "赤い", "adj", "red", [])])
    rows = [("私はエイズの研究をしている。", "I do research on AIDS."),
            ("エイズの研究。", "Research on AIDS."), ("エイズは病気だ。", "AIDS is a disease."),
            ("ウェブの研究。", "Research on the web."), ("ウェブを見る。", "I look at the web."),
            ("ウェブは大きい。", "The web is big."),
            ("赤いTシャツ。", "A red T-shirt."), ("私のTシャツ。", "My T-shirt."), ("Tシャツを買う。", "I buy a T-shirt.")]
    me.corpus("ja", "en", rows)
    c = me.build("ja", "en")
    heads = me.heads(c)
    me.look.eq(bool({"AIDS", "web"} & heads), False, heads)
    me.look.has("Tシャツ", heads)


@test("the pack: the brief's own words with a latin letter stay in chinese and japanese")
@on(SecondEvaluationChecks)
def _(t, me):
    # S1 2.3: "A head with Latin letters passes when the dictionary has it as an entry of the language
    # (T恤, X光, Eメール, PETボトル)"; what remains, so and OK in Chinese (好 and 所 filed only as their
    # forms here), is no word
    zh = ([(1, "T恤", "noun", "T-shirt", []), (2, "X光", "noun", "X-ray", []), (3, "OK", "intj", "okay", ["好"]),
           (4, "so", "noun", "a Latin page", ["所"]), (5, "我", "pron", "I, me", []), (6, "买", "verb", "to buy", []),
           (7, "红", "adj", "red", []), (8, "医生", "noun", "doctor", [])],
          [("我买T恤。", "I buy a T-shirt."), ("红T恤。", "A red T-shirt."), ("我的T恤。", "My T-shirt."),
           ("医生X光。", "The doctor's X-ray."), ("我X光。", "My X-ray."), ("X光好。", "The X-ray is good."),
           ("好。", "OK."), ("我好。", "I am good."), ("医生好。", "The doctor is good."),
           ("所好。", "The place is good.")], ("T恤", "X光"))
    ja = ([(1, "Eメール", "noun", "e-mail", []), (2, "PETボトル", "noun", "PET bottle", []),
           (3, "私", "pron", "I", []), (4, "赤い", "adj", "red", []), (5, "送る", "verb", "to send", [])],
          [("私のEメール。", "My e-mail."), ("Eメールを送る。", "I send an e-mail."), ("赤いEメール。", "A red e-mail."),
           ("私のPETボトル。", "My PET bottle."), ("赤いPETボトル。", "A red PET bottle."),
           ("PETボトルを送る。", "I send a PET bottle.")], ("Eメール", "PETボトル"))
    for code, (entries, rows, stay) in (("zh", zh), ("ja", ja)):
        with me.look.sub(code):
            me.tearDown()
            me.setUp()
            me.dictionary(code, entries)
            me.corpus(code, "en", rows)
            c = me.build(code, "en")
            heads = me.heads(c)
            for h in stay:
                me.look.has(h, heads)
            me.look.eq(bool({h for h in heads if not any(ord(ch) > 0x2e7f for ch in h)}), False, heads)


@test("the pack: a basic concept is moved up though another word's page names it first")
@on(SecondEvaluationChecks)
def _(t, me):
    # German weit's page begins "wide" and the pack teaches it as "far"; French super has a verb page "to
    # suck" and is taught as "great".  The concept's own word (breit, sucer) is moved to level 2 all the same
    words = ["casa", "gatto", "lontano", "tavolo", "porta", "vino", "largo", "sedia"]
    rows = []
    for i, w in enumerate(words):
        rows += [("Il %s è qui %d." % (w, j), "The %s is here." % w) for j in range(20 - 2 * i)]
    me.corpus("it", "en", rows)
    senses = {"largo": "wide, broad", "lontano": "wide\nlarge\nfar, distant"}
    # largo's page first, so that the concept's word is largo
    ids = {"largo": 1}
    me.dictionary("it", [(ids.get(w, 10 + i), w, "noun" if w not in ("largo", "lontano") else "adj",
                            senses.get(w, "thing %d" % i), []) for i, w in enumerate(words)])
    with patch.object(wordpack, "BAND_EDGES", (2, 4, 6, 8, 10)):
        b = WhichWord.loaded(me, "it")
        me.look.eq(b.words["lontano"].level, 2)
        me.look.eq(b.core_moved, ["largo"])
        me.look.eq(b.words["largo"].level, 2)


# رعاية "care" and سيارة "car": the English stem made care, caring and cared `car`, so the two shared one
# translation and the pack made them synonyms (TODOs/phase2/mend-words.md A3; the owner's answer W1 of
# 2026-12-11: a short word keeps its e, lib/getsyn.py SHORT_CVC)
AR_CARE = [("المستشفى يقدم رعاية جيدة للمرضى.", "The hospital gives good care to the sick."),
           ("تحتاج أمي إلى رعاية طبية كل يوم.", "My mother needs medical care every day."),
           ("رعاية الأطفال عمل مهم جدا.", "Caring for children is very important work."),
           ("شكرا على رعاية القطط في غيابي.", "Thank you for caring for the cats while I was away."),
           ("هي تعمل في رعاية كبار السن.", "She works in the care of old people."),
           ("لقد تلقى رعاية ممتازة في المستشفى.", "He received excellent care in the hospital.")]
AR_CAR = [("اشترى أخي سيارة جديدة أمس.", "My brother bought a new car yesterday."),
          ("سيارة أبي حمراء وكبيرة.", "My father's car is red and big."),
          ("لدينا سيارة صغيرة في البيت.", "We have a small car at home."),
          ("أين سيارة المدير الآن؟", "Where is the manager's car now?"),
          ("هذه سيارة سريعة جدا.", "This is a very fast car."),
          ("ركبنا سيارة صديقي إلى المدينة.", "We rode in my friend's car to the city.")]
AR_FILLER = [("ذهبت إلى السوق مع صديقي.", "I went to the market with my friend."),
             ("الجو جميل اليوم في المدينة.", "The weather is nice today in the city."),
             ("أكلنا الخبز والجبن في الصباح.", "We ate bread and cheese in the morning."),
             ("قرأ الطالب الكتاب في المكتبة.", "The student read the book in the library.")]


class CareIsNotCar(W.Tree):
    pass


@test("the pack: care and car are two translations and no synonyms")
@on(CareIsNotCar)
def _(t, me):
    me.corpus("ar", "en", AR_CARE + AR_CAR + AR_FILLER)
    me.dictionary("ar", [(1, "رعاية", "noun", "care", []), (2, "سيارة", "noun", "car", [])])
    c = me.build("ar", "en")
    keys = {r[0]: r[1] for r in c.execute("SELECT head, key FROM word")}
    care, car = keys["رعاية"], keys["سيارة"]
    trans = {k: {r[0] for r in c.execute("SELECT trans FROM trans WHERE key = ? AND trans != ''", (k,))}
             for k in (care, car)}
    me.look.has("care", trans[care])
    me.look.has("car", trans[car])
    me.look.eq(bool(trans[care] & trans[car]), False, trans)
    syn = {tuple(r) for r in c.execute("SELECT key, other FROM syn")}
    me.look.lacks((care, car), syn)
    me.look.lacks((car, care), syn)


@test("the pack: a form left out on purpose is named, with why, and a form of a word of the pack never is")
@on(Sentences)
def _(t, me):
    rows = CANE + FILLER_IT + [("Ehi, il cane di Roma è qui 24/7.", "Hey, the dog of Rome is here 24/7."),
                               ("Il super cane dorme bene.", "The super dog sleeps well.")]
    me.corpus("it", "en", rows)
    me.dictionary("it", ITALIAN_DICT + [(20, "il", "article", "the", []), (21, "ehi", "intj", "ugh, eh", []),
                                        (22, "super", "prefix", "super-", []), (23, "Roma", "name", "Rome", [])])
    c = me.build()
    left = {r[0]: r[1] for r in c.execute("SELECT form, why FROM leftout")}
    me.look.eq({f: left.get(f) for f in ("tom", "roma", "il", "ehi", "super", "24/7")},
               {"tom": "name", "roma": "name", "il": "grammar", "ehi": "interjection", "super": "affix", "24/7": "script"})
    me.look.eq(set(left.values()) - set(wordpack.LEFT_OUT), set())
    mine = {r[0] for r in c.execute("SELECT form FROM form")}
    me.look.ok("cane" in mine and not mine & set(left))
    me.look.eq(left.get("abbaiano"), None)          # a word the pack simply lacks: nobody left it out
