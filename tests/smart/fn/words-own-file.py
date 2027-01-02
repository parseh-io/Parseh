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
import syncpacks
import syncpeer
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


@test("your books beside a pack: a meaning with too little behind it is not said of a book's sentence, and one with enough is")
@on(Deck)
def _(t, me):
    c = me.joined()
    at, key = "chunk:%s:1" % SF.BOOK[0], "gatto"
    cols = [r[1] for r in c.execute("PRAGMA main.table_info(sent)")]
    base, made = open(wordpack.path_for("it", "en"), "rb").read(), []

    def said(n, holds, of, sql=(), dictionary=-1):
        """What the book's sentence says "gatto" is, where `n` of the pack's sentences give "cat", and `holds` of the `of`
        it kept."""
        with open(wordpack.path_for("it", "en"), "wb") as f:
            f.write(base)
        with sqlite3.connect(wordpack.path_for("it", "en")) as p:
            p.execute("UPDATE trans SET n = ?, dict_sense = ? WHERE key = ? AND trans = 'cat'", (n, dictionary, key))
            one = p.execute("SELECT * FROM sent WHERE source != 3 LIMIT 1").fetchone()
            p.execute("DELETE FROM sent WHERE key = ?", (key,))
            for i in range(of):
                row = dict(zip(cols, one), id=900000 + i, key=key, trans="cat" if i < holds else "", source=1,
                           src="Frase numero %d." % i, dst="Sentence number %d." % i, ref="made:%d" % i)
                p.execute("INSERT INTO sent (%s) VALUES (%s)" % (", ".join(row), ", ".join("?" * len(row))), tuple(row.values()))
            for q in sql:
                p.execute(q)
            made.append(1)              # (a pack is another by the time it was built, not by what its rows say)
            p.execute("INSERT OR REPLACE INTO meta VALUES ('built', ?)", ("2027-01-01 00:%02d" % len(made),))
        p.close()
        wordown.refresh("it", "en")
        c = me.open()
        r = c.execute("SELECT trans, hit FROM sent WHERE key = ? AND ref = ?", (key, at)).fetchone()
        return tuple(r or ("gone", "")), dict(c.execute("SELECT trans, n FROM own.vote WHERE key = ?", (key,)))

    some = wordown.WEAK_MEANING
    got, votes = said(some, 2, 5)
    t.eq(got, ("", ""), "no dictionary names it, five sentences give it, two of the word's five hold it: the sentence is kept and says no meaning")
    t.ok(votes.get("cat", 0) >= 1, "what the book's gloss says is still counted")
    t.eq(said(some, 2, 5, dictionary=0)[0][0], "cat", "the dictionary names it: said, with the same sentences")
    t.eq(said(some + 1, 2, 5)[0][0], "cat", "one sentence more gives it: said")
    t.eq(said(some, 3, 6)[0][0], "cat", "half of the word's sentences hold it: said")
    t.eq(said(some, 2, 5, ["UPDATE meaning SET kind = 'written' WHERE key = 'gatto' AND trans = 'cat'"])[0][0], "cat",
         "an entry written for the word names it: said")
    t.eq(said(some, 2, 5, ["UPDATE trans SET dict_sense = -1"])[0][0], "cat", "a dictionary that names no meaning in the pack has nothing against it: said")
    with patch.object(wordown, "WEAK_MEANING", 0):
        t.eq(said(1, 0, 5)[0][0], "cat", "and with the rule off, whatever is behind it")


@test("your books beside a pack: a form two words share is not asked as the one whose meaning only the sentences gave")
@on(Deck)
def _(t, me):
    me.joined()
    at, path = "chunk:%s:1" % SF.BOOK[0], wordpack.path_for("it", "en")
    base, made = open(path, "rb").read(), []

    def there(mine, other, shared=True):
        """Has "gatto" the book's sentence, whose gloss says "cat": `mine` and `other` are the dictionary's line that names
        "cat" for it and for "cane", of which "gatto" is made a form too (-1: none, the sentences alone gave it)."""
        with open(path, "wb") as f:
            f.write(base)
        with sqlite3.connect(path) as p:
            p.execute("UPDATE trans SET n = 50, dict_sense = ? WHERE key = 'gatto' AND trans = 'cat'", (mine,))
            p.execute("UPDATE trans SET trans = 'cat', shown = 'cat', dict_sense = ? WHERE key = 'cane' AND trans = 'dog'", (other,))
            p.execute("DELETE FROM also WHERE form = 'gatto'")
            if shared:
                p.execute("INSERT INTO also VALUES ('gatto', 'cane')")
            made.append(1)
            p.execute("INSERT OR REPLACE INTO meta VALUES ('built', ?)", ("2027-01-02 00:%02d" % len(made),))
        p.close()
        wordown.refresh("it", "en")
        return me.open().execute("SELECT 1 FROM sent WHERE key = 'gatto' AND ref = ?", (at,)).fetchone() is not None

    t.ok(not there(-1, 0), "the dictionary gives the meaning to the other word alone: the sentence is the other's")
    t.ok(there(0, 0), "it gives it to this word too: the sentence stays")
    t.ok(there(-1, -1), "it gives it to neither: the sentence stays")
    t.ok(there(-1, 0, shared=False), "the form is this word's alone: the sentence stays")


@test("your books beside a pack: with no dictionary to cut a text without spaces, one character beside an unknown one is no word")
@on(Deck)
def _(t, me):
    me.corpus("zh", "en", [("%s%s的风很%s。" % (w, p, a), "%s the wind %s is very %s." % (d, q, x)) for w, d in (("今天", "Today"), ("昨天", "Yesterday"), ("晚上", "At night"))
                           for p, q in (("外面", "outside"), ("这里", "here"), ("山上", "on the hill"), ("海边", "by the sea"))
                           for a, x in (("大", "strong"), ("冷", "cold"), ("小", "light"), ("热", "hot"), ("好", "nice"))])
    me.dictionary("zh", [(i, w, pos, g, []) for i, (w, pos, g) in enumerate((
        ("风", "noun", "wind"), ("大", "adj", "strong"), ("冷", "adj", "cold"), ("小", "adj", "light"), ("热", "adj", "hot"), ("好", "adj", "nice"),
        ("今天", "noun", "today"), ("昨天", "noun", "yesterday"), ("晚上", "noun", "night"), ("外面", "noun", "outside"), ("这里", "noun", "here"),
        ("山上", "noun", "hill"), ("海边", "noun", "seaside"), ("很", "adv", "very"), ("的", "particle", "of", )), 1)])
    wordpack.build("zh", "en", say=lambda *_a: None, sentence_model=False)
    with sqlite3.connect(wordpack.path_for("zh", "en")) as p:       # (a pack so small names few of its sentences' words)
        have = {f for (f,) in p.execute("SELECT form FROM form UNION SELECT form FROM leftout")}
        p.executemany("INSERT INTO leftout (form, why) VALUES (?, 'rare')", [(f,) for f in ("今天", "很", "的", "大", "好") if f not in have])
    p.close()
    d = SF.video(me.dirs["videos"], "cinese", "Un film", [("今天这里兜风很好。", "Going for a drive here is very nice today."), ("今天这里的风大。", "The wind here is strong today.")])
    p = Path(d) / "video.json"
    p.write_text(json.dumps(dict(json.loads(p.read_text(encoding="utf-8")), language="zh")), encoding="utf-8")

    def rows():
        wordown.refresh("zh", "en")
        with sqlite3.connect(wordown.path_for("zh", "en")) as o:
            got = {(k, src) for k, src in o.execute("SELECT key, src FROM sent WHERE source = 3")}
        o.close()
        return got
    me.put(patch.object(lookup, "DICT_DIR", os.path.join(me.tmp, "none")))
    got = rows()
    t.ok(("风", "今天这里的风大。") in got, "风 beside characters the pack knows is asked", got)
    t.ok(("风", "今天这里兜风很好。") not in got, "风 in 兜风, \"a drive\", is not: nothing here knows 兜", got)
    t.ok(("这里", "今天这里兜风很好。") in got, "a word of two characters beside it is", got)


@test("your books beside a pack: the gloss's word is not said of a word where another of the sentence, or a longer phrase, may have it")
@on(Deck)
def _(t, me):
    me.joined()
    path, lines = wordpack.path_for("it", "en"), json.dumps([{"t": "cat; (rare) black cat"}])
    base, made = open(path, "rb").read(), []
    me.video([("Il gatto con il cane dorme vicino al fuoco.", "The cat sleeps near the fire with the other one."),
              ("Un gatto vede il cane e un altro gatto nel prato.", "A cat sees the animal and another cat in the meadow."),
              ("Il gatto nero guarda la pioggia dalla finestra.", "The black cat watches the rain from the window."),
              ("La nonna ama il gatto della figlia.", "Grandmother loves her daughter's cat, a black one.")])

    def said(sql=()):
        """What the video's four sentences say "gatto" is."""
        with open(path, "wb") as f:
            f.write(base)
        with sqlite3.connect(path) as p:
            p.execute("UPDATE trans SET n = 50, dict_sense = 0 WHERE key = 'gatto' AND trans = 'cat'")
            p.execute("UPDATE dentry SET lines = ? WHERE key = 'gatto'", (lines,))
            for q in sql:
                p.execute(q)
            made.append(1)
            p.execute("INSERT OR REPLACE INTO meta VALUES ('built', ?)", ("2027-01-03 00:%02d" % len(made),))
        p.close()
        with patch.object(wordown, "OWN_KEEP", 20):
            wordown.refresh("it", "en")
        got = dict(me.open().execute("SELECT substr(ref, -3), trans FROM sent WHERE key = 'gatto' AND ref LIKE ?", ("chunk:%s:%%" % SF.GOOD[0],)))
        return [got.get("%d.0" % i) for i in range(4)]

    dog = "UPDATE trans SET trans = 'cat', shown = 'cat', dict_sense = %d WHERE key = 'cane' AND trans = 'dog'"
    small = "UPDATE word SET pos = 'adv' WHERE key = 'gatto'"
    def votes():
        return me.open().execute("SELECT n FROM own.vote WHERE key = 'gatto' AND trans = 'cat'").fetchone()
    t.eq(said(), ["cat"] * 4, "nothing else may have it: said in each")
    before = votes()
    got = said([dog % 0])
    t.eq(got[0], "", "the dictionary says it of another word of the sentence too, and the gloss holds it once: not said")
    t.eq(got[1], "cat", "the gloss holds it twice: said")
    t.eq(got[2:], ["cat", "cat"], "the other word is not in the sentence: said")
    t.eq(said([dog % -1])[0], "cat", "only the sentences gave it to the other word: said")
    got = said([small])
    t.eq(got[2], "", "a grammar word, and the gloss holds a longer phrase of its dictionary line: not said")
    t.eq(got[3], "cat", "the gloss holds the phrase's words apart: said")
    t.ok(before and votes() == before, "what the glosses say is still counted", (before, votes()))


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


@test("nothing learned goes with a pack: a word kept is read aloud as before, the next sync fetches nothing, and a stop in the copying leaves the old pack")
@on(Deck)
def _(t, me):
    me.build().close()
    path = wordpack.path_for("it", "en")
    r = wordstore.next("it", "en", {"word": "gatto"}, W.T0)
    wordstore.answer("it", "en", "gatto", {"form": r["post"]["form"], "result": "right", "ref": r["post"]["ref"], "trans": r["post"]["trans"]}, W.T0,
                     reps=r["post"]["reps"])
    # what a pack keeps by the sentence: how its words sound there, and what they are
    c = sqlite3.connect(path)
    h = wordgen.sentence_hash(c.execute("SELECT src FROM sent WHERE key = 'gatto' ORDER BY id").fetchone()[0])
    c.execute("INSERT INTO reading VALUES (?, 3, 5, 'GAT-to')", (h,))
    c.execute("INSERT INTO ezafe VALUES (?, 3)", (h,))
    c.execute("INSERT INTO role (src_h, at, len, key, pos) VALUES (?, 3, 5, 'gatto', 'noun')", (h,))
    c.execute("INSERT INTO pict (key, pid, names) VALUES ('gatto', 2406, 1)")
    c.commit()
    c.close()
    rows, entries = SF.corpus_and_dict()
    me.corpus("it", "en", [x for x in rows if "gatt" not in x[0].lower()])
    other = os.path.join(me.tmp, "other.db")
    shutil.copy(path, other + ".old")
    with patch.object(wordown, "keep_words", lambda *_a: 0):
        me.build().close()
    shutil.move(path, other)
    shutil.copy(other + ".old", path)
    mine = Path(path).read_bytes()

    def stop(*_a):
        raise KeyboardInterrupt
    with patch.object(wordgen, "sentence_hash", stop), me.look.raises(KeyboardInterrupt, ""):
        wordjobs.install(other, "it", "en", built_on="another", built_by="x", made_at=5, source_sha="a" * 64)
    t.eq(Path(path).read_bytes(), mine, "stopped while the words were copied, the old pack is as it was")
    wordjobs.install(other, "it", "en", built_on="another", built_by="x", made_at=5, source_sha="a" * 64)
    c = me.open()
    t.eq([c.execute("SELECT COUNT(*) FROM %s WHERE src_h = ?" % x, (h,)).fetchone()[0] for x in ("reading", "ezafe", "role")], [1, 1, 1],
         "the kept word's sentence is read aloud as before")
    t.eq(c.execute("SELECT COUNT(*) FROM pict WHERE key = 'gatto' AND pid = 2406").fetchone()[0], 1, "and it has its picture")
    t.ok(c.execute("SELECT COUNT(*) FROM trans WHERE key = 'gatto' AND trans = 'cat'").fetchone()[0], "and its meaning")
    # the computer it came from offers the same pack at every sync
    asked = []
    pull = type("Pull", (), {"partner": "x", "work": None, "_call": None})()
    row = {"sha": "b" * 64, "origin_sha": "a" * 64, "size": 10, "made_at": 5, "format": wordpack.PACK_FORMAT, "lang": "it", "gloss": "en"}
    me.put(patch.object(syncpeer, "partners", lambda: [{"id": "x", "name": "another"}]), patch.object(syncpacks, "_home", lambda: me.tmp), patch.object(syncpacks, "_fetch", lambda *a, **k: asked.append(a) or other),
           patch.object(syncpacks, "_arrived", lambda *a, **k: None), patch.object(syncpacks, "refusal", lambda *a, **k: ""))
    t.eq((syncpacks.after_pull(pull, {"word_packs": {"it-en": row}}), asked), ([], []), "the next sync takes this pack for the one it came as")
    t.eq(syncpacks.offers("it", "en"), [], "and the page offers nothing to take")
    got = syncpacks.after_pull(pull, {"word_packs": {"it-en": dict(row, made_at=6)}})
    t.eq([x["what"] for x in got], ["replaced"], "a newer one is fetched")


@test("your books beside a pack: a word the pack lacks is written as it stands inside a sentence, not with a sentence's capital")
@on(Deck)
def _(t, me):
    rows, entries = SF.corpus_and_dict()
    me.dictionary("it", entries + [(30, "il", "article", "the", ["la", "lo"]), (31, "una", "article", "a", ["un"]), (50, "purtroppo", "adv", "unfortunately", [])])
    me.build().close()
    SF.book(me.dirs["books"], "nuovo", "Un libro nuovo", [("Volpe e gatto dormono sempre insieme.", "Fox and cat always sleep together."),
            ("Il gatto guarda la volpe da lontano.", "The cat watches the fox from afar."), ("Purtroppo il gatto dorme in giardino.", "Unfortunately the cat sleeps in the garden.")])
    wordown.refresh("it", "en")
    got = {x["word"]: x for x in wordown.missing("it", "en", "book:nuovo")}
    t.ok("volpe" in got and "Volpe" not in got, "met inside a sentence, it is written so", sorted(got))
    x = got.get("volpe") or {"chunk": {"src": "", "start": 0, "end": 0}, "times": 0}
    t.eq((x["chunk"]["src"][x["chunk"]["start"]:x["chunk"]["end"]], x["times"]), ("volpe", 2), "with the sentence it stands in, and both times counted")
    t.ok("purtroppo" in got and "Purtroppo" not in got, "only ever at the start, it is written as the dictionary has it", sorted(got))


@test("your books beside a pack: a stop in the middle of a shelf keeps every title read before it, and the next look reads the rest alone")
@on(Deck)
def _(t, me):
    me.build().close()
    SF.book(me.dirs["books"], "nuovo", "Un libro nuovo", NEW)
    real, done = wordown._read_title, []

    def second(deck, o, topic, items):
        if len(done) == 2:
            raise KeyboardInterrupt
        done.append(topic)
        return real(deck, o, topic, items)
    with patch.object(wordown, "STEP", 0), patch.object(wordown, "_read_title", second), me.look.raises(KeyboardInterrupt, ""):
        wordown.refresh("it", "en")
    left = os.path.join(me.dirs["corpus"], ".it-en.chunks.db.part")
    for name in (left, left + "-journal"):
        Path(name).write_bytes(b"half a file")
    t.eq(sorted(x["topic"] for x in wordown.state("it", "en")["titles"] if x["state"] == "ready"), sorted(done), "the titles read are in the deck")
    t.eq(wordown.behind("it", "en"), 2, "and two are known to be left")
    t.eq(len(wordown.refresh("it", "en")), 2, "which the next look reads, and no other")
    t.ok(not (os.path.exists(left) or os.path.exists(left + "-journal")), "the unfinished file is gone")
    gone_through = []
    with patch.object(wordown, "pack_print", lambda *a: gone_through.append("the pack") or "another"), \
            patch.object(wordpack, "shelf_read", lambda *a: gone_through.append("a book") or []):
        t.eq((wordown.behind("it", "en"), gone_through), (0, []), "with nothing behind, no book is read and no pack gone through to know it")
    for name in (left, left + "-journal"):
        Path(name).write_bytes(b"half a file")
    wordown.refresh("it", "en")
    t.ok(not (os.path.exists(left) or os.path.exists(left + "-journal")), "nor is one left where there is nothing to read")
