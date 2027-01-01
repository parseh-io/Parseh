# SPDX-License-Identifier: GPL-3.0-or-later
"""YOUR BOOKS AND VIDEOS BESIDE A PRACTICE PACK (lib/wordown.py, a0.8.11): a deck is a pack and a file of this install's own
books and videos, which follows them by itself.  Italian glossed in English, built by the real builder in a tree of the
test's own, with a book and two videos on its shelf (tests/words_shelf_fixture.py)."""
import json
import os
import shutil
import sqlite3
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from fn import test
import lookup
import packpublish as pp
import scene
import test_wordpack as TP
import wordgen
import wordjobs
import wordown
import wordpack
import wordstore
import words_shelf_fixture as SF

W = scene.LOADED["words-rules"]
on = W.on
BOOK, GOOD, BAD = "book:" + SF.BOOK[0], "video:" + SF.GOOD[0], "video:" + SF.BAD[0]
NEW = [("Il cane mangia la pasta con il formaggio.", "The dog eats the pasta with cheese."),
       ("Una volpe guarda il cane da lontano.", "A fox watches the dog from afar."),
       ("La volpe corre nel bosco ogni notte.", "The fox runs in the wood every night.")]


class Deck(W.Tree):
    def setUp(self):
        super().setUp()
        wordstore._PACKS.clear()
        wordstore._SCHED.clear()
        SF.shelf(self.dirs["books"], self.dirs["videos"])
        rows, entries = SF.corpus_and_dict()
        self.corpus("it", "en", rows)
        self.dictionary("it", entries + [(30, "il", "article", "the", ["la", "lo"]), (31, "una", "article", "a", ["un"])])

    def open(self):
        c = wordstore._open_pack("it", "en")
        self.after(c.close)
        return c

    def own(self, c=None):
        """{(word, ref without its place)} of the sentences of the books and videos, as the study sees them."""
        return {(k, r.rpartition(":")[0]) for k, r in (c or self.open()).execute("SELECT key, ref FROM sent WHERE source = 3")}

    def video(self, rows, vid=SF.GOOD[0], title=SF.GOOD[1]):
        d = os.path.join(self.dirs["videos"], "italian", vid)
        shutil.rmtree(d, ignore_errors=True)
        SF.video(self.dirs["videos"], vid, title, rows)

    def pack_as_it_is(self):
        st = os.stat(wordpack.path_for("it", "en"))
        return st.st_mtime_ns, st.st_size


@test("your books beside a pack: a book added is in the deck with no build, its meaning sorted, and its words the pack lacks are listed")
@on(Deck)
def _(t, me):
    c = me.joined()
    was = me.pack_as_it_is()
    t.eq(c.execute("SELECT COUNT(*) FROM main.sent WHERE source = 3").fetchone()[0], 0, "the pack itself holds none of them")
    t.ok(("gatto", "chunk:" + SF.BOOK[0]) in me.own(c), "a word of the pack has the book's chunk")
    r = c.execute("SELECT trans, src, at, len, origin FROM sent WHERE key = 'gatto' AND ref = 'chunk:%s:1'" % SF.BOOK[0]).fetchone()
    t.eq((r[0], r[1][r[2]:r[2] + r[3]]), ("cat", "gatto"), "sorted to the meaning its gloss gives, and found where it stands")
    t.eq(json.loads(r[4])["book"], SF.BOOK[1], "it names the book")
    SF.book(me.dirs["books"], "nuovo", "Un libro nuovo", NEW)
    t.eq(wordown.refresh("it", "en"), ["book:nuovo"], "the new book alone is read")
    t.ok(("cane", "chunk:nuovo") in me.own(), "and its sentence can be asked")
    t.eq(me.pack_as_it_is(), was, "the pack was not touched")
    row = next(x for x in wordown.state("it", "en")["titles"] if x["topic"] == "book:nuovo")
    t.eq((row["state"], row["chunks"], row["on"]), ("ready", 3, True), "its row says it is ready")
    lacks = wordown.missing("it", "en", "book:nuovo")
    t.eq((lacks[0]["word"], lacks[0]["times"]), ("volpe", 2), "the word it says most often that the pack has not comes first")
    ch = lacks[0]["chunk"]
    t.eq((ch["src"][ch["start"]:ch["end"]], ch["dst"]), ("volpe", NEW[1][1]), "with the chunk it stands in")
    t.ok(not ([x for x in lacks if x["word"].lower() in ("cane", "la", "il", "una")]), "a word of the pack, or a small word left out of it, is not listed")
    t.eq(row["missing"], len(lacks), "and the row counts them")


@test("your books beside a pack: a meaning changed is read again alone, and the sentence follows it")
@on(Deck)
def _(t, me):
    c = me.joined()
    at = "chunk:%s:1.0" % SF.GOOD[0]
    t.eq(c.execute("SELECT trans FROM sent WHERE key = 'gatto' AND ref = ?", (at,)).fetchone()[0], "cat", "the meaning before")
    others = lambda c: [tuple(r) for r in c.execute("SELECT id, topic FROM own.chunk WHERE topic != ? ORDER BY id", (GOOD,))]  # noqa: E731
    before = others(c)
    me.video([SF.GOOD_CHUNKS[0], (SF.GOOD_CHUNKS[1][0], "It watches the rain from the window.")])
    t.eq({x["topic"]: x["state"] for x in wordown.state("it", "en")["titles"]}[GOOD], "waiting", "until it is read again the row says so")
    t.eq(wordown.refresh("it", "en"), [GOOD], "only that video is read")
    c = me.open()
    r = c.execute("SELECT trans, dst FROM sent WHERE key = 'gatto' AND ref = ?", (at,)).fetchone()
    t.eq(tuple(r or ()), ("", "It watches the rain from the window."), "the new gloss names no cat: the sentence is kept and says no meaning")
    t.eq(others(c), before, "the other titles' rows are as they were")
    t.eq(wordown.refresh("it", "en"), [], "asked again with nothing changed, nothing is done")


@test("your books beside a pack: a book removed takes its sentences and its topic, and nothing of the progress")
@on(Deck)
def _(t, me):
    me.joined()
    r = wordstore.next("it", "en", {"topic": BOOK, "only": "1"}, W.T0)
    wordstore.answer("it", "en", r["unit"], {"form": r["post"]["form"], "result": "right", "ref": r["post"]["ref"], "trans": r["post"]["trans"]},
                     W.T0, reps=r["post"]["reps"])
    shutil.rmtree(os.path.join(me.dirs["books"], "italian", SF.BOOK[0]))
    t.eq(wordown.refresh("it", "en"), [BOOK], "the book gone is what changed")
    c = me.open()
    t.ok(not ([x for x in me.own(c) if x[1] == "chunk:" + SF.BOOK[0]]), "no sentence of it is left")
    t.eq(c.execute("SELECT COUNT(*) FROM topic WHERE topic = ?", (BOOK,)).fetchone()[0], 0, "nor its topic")
    t.ok(wordstore._schedules(wordstore.pair_dir("it", "en")).get(r["unit"]), "the word answered keeps what was learned")
    t.eq(wordstore.next("it", "en", {"word": r["unit"]}, W.T0 + timedelta(days=30))["state"], "ok", "and is asked from its other sentences")


@test("your books beside a pack: a pack built with the chunks inside gains the file by itself, and asks for no build")
@on(Deck)
def _(t, me):
    # a pack as a0.8.10 wrote it: the chunks in its own tables, a shelf in its meta, none of the newer tables
    me.build().close()
    c = sqlite3.connect(wordpack.path_for("it", "en"))
    c.execute("INSERT INTO sent (key, trans, source, src, dst, form, at, len, level, words, whole, ref, origin, others, help) VALUES "
              "('cane', 'dog', 3, 'Il cane di ieri era nero.', 'Yesterday''s dog was black.', 'cane', 3, 4, 1, 6, 1, 'chunk:andato:0', '{}', '[]', '')")
    c.execute("INSERT INTO topic VALUES ('cane', 'book:andato', 'book:andato')")
    c.execute("UPDATE word SET nsent = nsent + 1 WHERE key = 'cane'")
    c.execute("INSERT OR REPLACE INTO meta VALUES ('shelf', ?)", (json.dumps({"book:andato": "Un libro andato"}),))
    c.execute("INSERT OR REPLACE INTO meta VALUES ('shelf_read', ?)", (json.dumps({"book:andato": [1, "x"]}),))
    for name in ("also", "phrase", "leftout", "variant"):
        c.execute("DROP TABLE %s" % name)
    c.commit()
    c.close()
    t.ok(("cane", "chunk:andato") in me.own(), "until the file is made the study goes on with what the pack holds")
    t.eq(wordjobs.pack_state("it", "en")["state"], "current", "and nothing asks for a build because of the books")
    wordown.refresh("it", "en")
    got = me.own()
    t.ok(not ([x for x in got if x[1] == "chunk:andato"]), "the chunks inside it are not asked any more")
    t.ok({("cane", "chunk:" + SF.BOOK[0]), ("gatto", "chunk:" + SF.GOOD[0])} <= got, "the books here are", got)
    c = me.open()
    t.eq(c.execute("SELECT nsent FROM word WHERE key = 'cane'").fetchone()[0],
         c.execute("SELECT COUNT(*) FROM sent WHERE key = 'cane'").fetchone()[0], "and the word's count is of what it has")


@test("your books beside a pack: with no dictionary here the book is read by the pack's own tables")
@on(Deck)
def _(t, me):
    rows, entries = SF.corpus_and_dict()
    me.dictionary("it", entries + [(30, "il", "article", "the", ["la", "lo"]), (40, "per caso", "adv", "by chance", []), (41, "caso", "noun", "case", []), (42, "per", "prep", "for", [])])
    me.corpus("it", "en", rows + [("Questo caso è molto strano.", "This case is very strange."), ("Il caso del museo è chiuso.", "The museum case is closed."),
                                  ("Un caso simile accade ogni anno.", "A similar case happens every year."),
                                  ("Questo regalo è per mia nonna.", "This gift is for my grandmother."), ("Lavora per una banca grande.", "He works for a big bank.")])
    me.build().close()
    me.put(patch.object(lookup, "DICT_DIR", os.path.join(me.tmp, "none")))
    SF.book(me.dirs["books"], "nuovo", "Un libro nuovo", [("Il gatto incontra per caso una volpe.", "The cat meets a fox by chance.")] + NEW)
    c = me.joined(build=False)
    t.ok({("cane", "chunk:nuovo"), ("gatto", "chunk:nuovo")} <= me.own(c), "its words have its sentences", me.own(c))
    t.ok(not (("caso", "chunk:nuovo") in me.own(c)), "a word inside a set phrase of the dictionary is not asked there, the dictionary here or not")
    t.has([x["word"] for x in wordown.missing("it", "en", "book:nuovo")], "volpe", "and the words it lacks are listed")


@test("nothing learned goes with a pack: a word studied that the next one lacks is kept, built here or come from elsewhere")
@on(Deck)
def _(t, me):
    me.build().close()
    path = wordpack.path_for("it", "en")
    r = wordstore.next("it", "en", {"word": "gatto"}, W.T0)
    wordstore.answer("it", "en", "gatto", {"form": r["post"]["form"], "result": "right", "ref": r["post"]["ref"], "trans": r["post"]["trans"]}, W.T0,
                     reps=r["post"]["reps"])
    had = [r[0] for r in me.open().execute("SELECT src FROM sent WHERE key = 'gatto' ORDER BY id")]
    rows, entries = SF.corpus_and_dict()
    less = [x for x in rows if "gatt" not in x[0].lower()]
    me.corpus("it", "en", less)
    for name in ("a build", "a pack from elsewhere"):
        if name == "a build":
            me.build().close()
        else:
            other = os.path.join(me.tmp, "other.db")
            with patch.object(wordown, "keep_words", lambda *_a: 0):
                me.build().close()
            shutil.copy(path, other)
            t.eq(sqlite3.connect(other).execute("SELECT COUNT(*) FROM word WHERE key = 'gatto'").fetchone()[0], 0, "a pack that has not the word")
            me.corpus("it", "en", rows)
            me.build().close()
            wordjobs.install(other, "it", "en", built_on="another", built_by="x", made_at=1)
        c = me.open()
        t.eq([r[0] for r in c.execute("SELECT src FROM sent WHERE key = 'gatto' AND source != 3 ORDER BY id")], had, "%s: the word is there with its sentences" % name)
        t.eq(json.loads(c.execute("SELECT value FROM main.meta WHERE key = 'kept'").fetchone()[0]), ["gatto"], "%s: and the pack says it was kept" % name)
        t.eq(wordstore.next("it", "en", {"word": "gatto"}, W.T0 + timedelta(days=40))["state"], "ok", "%s: it is asked when it is due" % name)
    with me.look.raises(pp.PublishError, "own study or books"):
        pp.split(path, os.path.join(me.tmp, "out"), "it-en-2027-01-02", "a0.8.11", [{"id": "sentences", "sha256": "ab"}], [])


@test("your books beside a pack: one choice where there were two, and an older Parseh reads it in both")
@on(Deck)
def _(t, me):
    me.joined()
    d = wordstore.pair_dir("it", "en")
    data = wordstore._pair("it", "en")
    data["settings"].update(shelf_study={"off": [GOOD], "videos": True}, shelf_build={"off": [BAD], "videos": True})
    wordstore._write_json(os.path.join(d, "pair.json"), data)
    both = {"off": sorted([BAD, GOOD]), "videos": True}
    s = wordstore.settings("it", "en")
    t.eq((s["shelf_study"], s["shelf_build"]), (both, both), "what either left out stays out")
    t.eq({x["topic"]: x["on"] for x in wordown.state("it", "en")["titles"]}, {BOOK: True, GOOD: False, BAD: False}, "and the rows say so")
    wordown.choose("it", "en", {"off": [BAD], "videos": True})
    kept = json.loads(Path(d, "pair.json").read_text(encoding="utf-8"))["settings"]
    t.eq(kept["shelf_study"], kept["shelf_build"], "a choice is written in both places")
    wordown.refresh("it", "en")
    t.eq({r for _k, r in me.own()}, {"chunk:" + SF.BOOK[0], "chunk:" + SF.GOOD[0]}, "the video left out gives nothing, the one put back is there")


@test("your books beside a pack: a pack deleted takes the file with it")
@on(Deck)
def _(t, me):
    me.joined()
    own = wordown.path_for("it", "en")
    t.ok(os.path.exists(own), "the file is there")
    wordjobs.delete("it", "en")
    t.ok(not (os.path.exists(own) or os.path.exists(wordpack.path_for("it", "en"))), "the pack deleted, both are gone")


@test("your books beside a pack: a pack published, joined where there is no dictionary, and a book added to it")
@on(Deck)
def _(t, me):
    shutil.rmtree(me.dirs["books"])
    shutil.rmtree(me.dirs["videos"])
    os.makedirs(me.dirs["books"])
    os.makedirs(me.dirs["videos"])
    me.build(sentence_model=False).close()
    got = pp.split(wordpack.path_for("it", "en"), os.path.join(me.tmp, "out"), "it-en-2027-01-02", "a0.8.11", [{"id": "sentences", "sha256": "ab"}], [])
    there = os.path.join(me.tmp, "there")
    os.makedirs(os.path.join(there, "corpus"))
    me.put(patch.object(wordpack, "CORPUS_DIR", os.path.join(there, "corpus")), patch.object(wordstore, "WORDS_DIR", os.path.join(there, "words")),
           patch.object(lookup, "DICT_DIR", os.path.join(there, "dict")))
    joined = os.path.join(there, "arrived.db")
    pp.join(got["words"], joined, **{k: got[k] for k in ("pict", "sounds") if got.get(k)})
    wordjobs.install(joined, "it", "en", built_on="", built_by="", made_at=1)
    t.eq(me.own(), set(), "the pack as it arrived")
    SF.book(me.dirs["books"], "nuovo", "Un libro nuovo", NEW + SF.BOOK_CHUNKS)
    wordown.refresh("it", "en")
    t.ok({("cane", "chunk:nuovo"), ("gatto", "chunk:nuovo")} <= me.own(), "the book's sentences are in it", me.own())
    r = wordstore.next("it", "en", {"topic": "book:nuovo", "only": "1"}, W.T0)
    t.ok(r["state"] == "ok" and r["post"]["ref"].startswith("chunk:nuovo:"), "and one is asked", r)
    shutil.rmtree(os.path.join(me.dirs["books"], "italian", "nuovo"))
    wordown.refresh("it", "en")
    t.eq(me.own(), set(), "the book removed, they are gone")


@test("your books beside a pack: the file is no sentence collection and no dictionary of the other builds")
@on(Deck)
def _(t, me):
    import corpus
    me.joined()
    t.ok(os.path.isfile(wordown.path_for("it", "en")), "the file is there")
    t.eq(corpus.installed(), [("it", "en")], "the collections installed are the collections alone")
    # (a deck of English beside it: the builder looks at English's other files to count its small words)
    shutil.copy(wordown.path_for("it", "en"), os.path.join(me.dirs["corpus"], "en-fr.chunks.db"))
    opened = []
    real = wordpack._ro
    with patch.object(wordpack, "_ro", lambda p: opened.append(os.path.basename(str(p))) or real(p)):
        me.build().close()
    t.ok(not ([p for p in opened if p.endswith(".chunks.db")]), "a build never opens it")


def rows_of(path):
    """Everything a file holds, its rows' numbers left out."""
    c = sqlite3.connect(path)
    try:
        out = {t: sorted(tuple(r) for r in c.execute("SELECT %s FROM %s" % (cols, t))) for t, cols in (
            ("title", "topic, title, chunks, print, used"), ("chunk", "topic, place, src, dst, whole, n, words"),
            ("sent", "key, trans, src, dst, form, at, len, hit, level, words, whole, ref, origin, others, help"),
            ("topic", "key, topic, source"), ("vote", "key, trans, n"), ("more", "key, n"),
            ("lacks", "topic, form, word, times, heads, src, dst, ref, at, len"))}
        out["has"] = sorted(c.execute("SELECT c.topic, c.place, h.key, h.form, h.sure FROM has h JOIN chunk c ON c.id = h.chunk"))
        return out
    finally:
        c.close()


@test("your books beside a pack: changed a step at a time, the file is the one made whole")
@on(Deck)
def _(t, me):
    me.joined().close()
    path = wordown.path_for("it", "en")
    me.video([SF.GOOD_CHUNKS[1], ("Il pesce del film nuota nel mare.", "The fish in the film swims in the sea.")])
    wordown.refresh("it", "en")
    SF.book(me.dirs["books"], "nuovo", "Un libro nuovo", NEW)
    wordown.refresh("it", "en")
    SF.video(me.dirs["videos"], "doppio", "Lo stesso film", SF.GOOD_CHUNKS)      # a sentence two titles say
    wordown.refresh("it", "en")
    me.video([(NEW[0][0], "It eats the pasta with cheese."), SF.GOOD_CHUNKS[1]])
    wordown.refresh("it", "en")
    wordown.choose("it", "en", {"off": [BOOK], "videos": True})
    shutil.rmtree(os.path.join(me.dirs["videos"], "italian", "doppio"))
    wordown.refresh("it", "en")
    steps = rows_of(path)
    os.remove(path)
    wordown.refresh("it", "en")
    whole = rows_of(path)
    for k in whole:
        t.eq(steps[k], whole[k], "the rows of %s" % k)


@test("your books beside a pack: what the person's own glosses say of a word is counted for the glosser, as when they were inside it")
@on(Deck)
def _(t, me):
    import glosslexicon
    me.joined().close()
    with patch.object(glosslexicon, "LEXICON_DIR", os.path.join(str(t.tmp), "lexicon")):
        before = glosslexicon.sources_stamp("it", "en")
        t.eq(wordown.said_of("it", "en", "gatto"), ({}, []), "a few chunks say nothing")
        many = [("Il gatto numero %d guarda la pioggia." % i, "Cat number %d watches the rain." % i) for i in range(40)]
        SF.book(me.dirs["books"], "gatti", "I gatti", many)
        wordown.refresh("it", "en")
        votes, near = wordown.said_of("it", "en", "gatto")
        t.ok(votes.get("cat", 0) >= 40 and near, "forty of them are counted", votes)
        after = glosslexicon.sources_stamp("it", "en")
        t.ok(after != before, "and the word is compiled again")
        c = sqlite3.connect(wordpack.path_for("it", "en"))
        n = c.execute("SELECT n FROM trans WHERE key = 'gatto' AND trans = 'cat'").fetchone()[0]
        c.close()
        seen = max(x["seen"] for x in glosslexicon.senses("it", "en", "gatto"))
        t.eq(seen, n + votes["cat"], "its meaning has the pack's sentences and the person's")
        shutil.rmtree(os.path.join(me.dirs["books"], "italian", "gatti"))
        SF.book(me.dirs["books"], "gatti", "I gatti", many + [("Il gatto dorme qui.", "The cat sleeps here.")])
        wordown.refresh("it", "en")
        t.eq(glosslexicon.sources_stamp("it", "en"), after, "one more chunk compiles nothing again")
        wordown.choose("it", "en", {"off": ["book:gatti"], "videos": True})
        wordown.refresh("it", "en")
        t.eq((wordown.said_of("it", "en", "gatto"), glosslexicon.sources_stamp("it", "en")), (({}, []), before), "left out, it says nothing")


@test("your books beside a pack: a text written without spaces is cut once, whatever changes after")
@on(Deck)
def _(t, me):
    import corpus
    me.corpus("it", "zh", [("Il gatto %s sempre %s." % (v, w), "猫%s在%s。" % (x, z)) for v, x in (("dorme", "睡"), ("mangia", "吃"), ("gioca", "玩"))
                           for w, z in (("qui", "这里"), ("fuori", "外面"), ("in casa", "家里"), ("nel parco", "公园里"), ("sul tetto", "屋顶上"))] +
              [("Il treno numero %d parte presto." % i, "火车第%d号很早开。" % i) for i in range(60)])
    me.dictionary("zh", [(i, w, "noun", g, []) for i, (w, g) in enumerate((("猫", "cat"), ("火车", "train"), ("睡", "sleep"), ("沙发", "sofa"), ("公园", "park")), 1)])
    rows = [("Il gatto numero %d dorme sul divano." % i, "第%d只猫睡在沙发上。" % i) for i in range(20)]
    d = SF.video(me.dirs["videos"], "cinese", "Un film", rows)
    p = Path(d) / "video.json"
    p.write_text(json.dumps(dict(json.loads(p.read_text(encoding="utf-8")), gloss="zh")), encoding="utf-8")
    wordpack.build("it", "zh", say=lambda *_a: None, sentence_model=False)
    cut, real = [], corpus.words_of

    def words_of(code, text, *a, **k):
        if code.startswith("zh"):
            cut.append(text)
        return real(code, text, *a, **k)
    with patch.object(corpus, "words_of", words_of):
        wordown.refresh("it", "zh")
        t.ok(len(set(cut)) >= 20, "the glosses are cut", len(set(cut)))
        cut.clear()
        p = Path(d) / "annotations.json"
        p.write_text(p.read_text(encoding="utf-8").replace("第7只猫", "第7只白猫"), encoding="utf-8")
        t.eq(wordown.refresh("it", "zh"), ["video:cinese"], "one gloss changed")
        t.eq(cut, ["第7只白猫睡在沙发上。"], "and it alone is cut again")
