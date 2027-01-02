# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT A REVIEW OF THE MODULAR DECKS FOUND (2027-01-02; lib/wordown.py, a0.8.11), each fault by the number it has there.
The deck is fn/words-own-file.py's: Italian glossed in English, a book and two videos on its shelf."""
import contextlib
import errno
import json
import os
import shutil
import sqlite3
import threading
import time
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from fn import test
import lookup
import scene
import wordgen
import wordjobs
import wordown
import wordpack
import wordstore
import words_shelf_fixture as SF

W = scene.LOADED["words-rules"]
on = W.on
BOOK, GOOD, BAD = "book:" + SF.BOOK[0], "video:" + SF.GOOD[0], "video:" + SF.BAD[0]
T0 = W.T0


class Deck(W.Tree):
    def setUp(self):
        super().setUp()
        for x in (wordstore._PACKS, wordstore._SCHED, wordown._FAILED, wordown._ANY, wordown._LOOKED, wordown._PRINTS, wordown._ASKED):
            x.clear()
        SF.shelf(self.dirs["books"], self.dirs["videos"])
        rows, entries = SF.corpus_and_dict()
        self.corpus("it", "en", rows)
        self.dictionary("it", entries + [(30, "il", "article", "the", ["la", "lo"]), (31, "una", "article", "a", ["un"])])

    def open(self):
        c = wordstore._open_pack("it", "en")
        self.after(c.close)
        return c

    def own(self, c=None):
        return {(k, r) for k, r in (c or self.open()).execute("SELECT key, ref FROM sent WHERE source = 3")}

    def study(self, word):
        r = wordstore.next("it", "en", {"word": word}, T0)
        wordstore.answer("it", "en", word, {"form": r["post"]["form"], "result": "right", "ref": r["post"]["ref"],
                                            "trans": r["post"]["trans"]}, T0, reps=r["post"]["reps"])

    def without_gatto(self):
        """A pack of the same sentences but those of gatto, which it therefore does not have -> its path."""
        rows, _entries = SF.corpus_and_dict()
        path, other = wordpack.path_for("it", "en"), os.path.join(self.tmp, "other.db")
        shutil.copy(path, other + ".mine")
        self.corpus("it", "en", [x for x in rows if "gatt" not in x[0].lower()])
        with patch.object(wordown, "keep_words", lambda *_a: 0):
            self.build().close()
        shutil.move(path, other)
        shutil.copy(other + ".mine", path)
        return other

    def as_an_older_parseh_left_it(self, path):
        """The tables a pack has had only since a0.8.11, gone from it."""
        c = sqlite3.connect(path)
        for name in ("variant", "leftout", "also", "phrase"):
            c.execute("DROP TABLE IF EXISTS %s" % name)
        c.commit()
        c.close()

    def has(self, word):
        with sqlite3.connect(wordpack.path_for("it", "en")) as c:
            return c.execute("SELECT COUNT(*) FROM sent WHERE key = ? AND source != 3", (word,)).fetchone()[0]

    def background(self):
        """The background's state as a server's, without its thread: what is asked of it is looked at by the test."""
        self.put(patch.dict(wordown._STATE, {"on": True, "busy": None}))
        self.after(wordown._ASKED.clear)

    def went(self, fn, *a, **kw):
        """What stopped it, "" where it came to its end."""
        try:
            fn(*a, **kw)
            return ""
        except Exception as e:                                # noqa: BLE001
            return "%s: %s" % (type(e).__name__, e)

    def japanese(self, n):
        """A Japanese pack built with a dictionary, which is then not here any more, and a video of `n` chunks."""
        import test_wordpack as TP
        import corpus
        what = [("本", "book"), ("水", "water"), ("花", "flower"), ("木", "tree"), ("魚", "fish"), ("鳥", "bird")]
        where = [("庭", "garden"), ("家", "house"), ("町", "town"), ("駅", "station")]
        self.words = [("猫", "cat"), ("犬", "dog")] + what + where
        self.dictionary("ja", [(i, w, "noun", en, []) for i, (w, en) in enumerate(self.words, 1)])
        TP.make_corpus(corpus.path_for("ja", "en"), "ja", [
            ("%sと%sが%sにある。" % (a, b, p), "A %s and a %s are in the %s." % (x, y, q))
            for a, x in what + [("猫", "cat"), ("犬", "dog")] for b, y in what if a != b for p, q in where])
        self.build("ja", "en").close()
        self.put(patch.object(lookup, "DICT_DIR", os.path.join(self.tmp, "none")))
        with sqlite3.connect(wordpack.path_for("ja", "en")) as c:
            have = {k for (k,) in c.execute("SELECT key FROM word")}
        self.t.ok({"猫", "犬", "庭"} <= have, "(the pack made for the test has its words)", sorted(have))
        both = [(a, b, p) for a in self.words[:2] + what for p in where for b in what if a != b]
        self.japanese_video("vja", [("%sと%sが%sに%d匹いる。" % (a[0], b[0], p[0], i), "There are %d: a %s and a %s, in the %s." % (i, a[1], b[1], p[1]))
                                    for i, (a, b, p) in ((i, both[i % len(both)]) for i in range(n))])

    def japanese_video(self, vid, rows):
        d = Path(self.dirs["videos"], "japanese", vid)
        d.mkdir(parents=True)
        (d / "video.json").write_text(json.dumps({"id": vid, "title": vid, "language": "ja", "gloss": "en"}), encoding="utf-8")
        (d / "annotations.json").write_text(json.dumps({"video": vid, "segments": [
            {"start": i, "chunks": [{"fa": a, "en": b}]} for i, (a, b) in enumerate(rows)]}), encoding="utf-8")

    def damage(self, path, pages=None):
        """A file with these of its pages overwritten (all but the first, where none is named)."""
        with sqlite3.connect(path) as c:
            size = c.execute("PRAGMA page_size").fetchone()[0]
        c.close()
        data = bytearray(Path(path).read_bytes())
        for n in pages or range(2, len(data) // size + 1):
            data[(n - 1) * size:n * size] = b"\x5a" * size
        Path(path).write_bytes(data)

    def rows(self):
        return {x["topic"]: x for x in wordown.state("it", "en")["titles"]}


@test("1: a word studied is kept where the pack before, or the new one, is an older Parseh's")
@on(Deck)
def _(t, me):
    for name in ("the pack before is older", "the new pack is older"):
        me.setUp()
        me.build().close()
        me.study("gatto")
        path = wordpack.path_for("it", "en")
        other = me.without_gatto()
        me.as_an_older_parseh_left_it(path if name == "the pack before is older" else other)
        t.eq(me.went(wordjobs.install, other, "it", "en", built_on="another", built_by="x", made_at=1), "", "%s: it is put in place" % name)
        t.ok(me.has("gatto"), "%s: the word and its sentences are in the new one" % name)
        t.eq(wordstore.next("it", "en", {"word": "gatto"}, T0 + timedelta(days=40))["state"], "ok", "%s: and it is asked" % name)
    me.setUp()
    me.build().close()
    me.study("gatto")
    me.as_an_older_parseh_left_it(wordpack.path_for("it", "en"))
    me.corpus("it", "en", [x for x in SF.corpus_and_dict()[0] if "gatt" not in x[0].lower()])
    me.build().close()
    t.ok(me.has("gatto"), "and after a build here")


@test("1: where the words studied cannot be copied, the new pack does not take the old one's place, and says why")
@on(Deck)
def _(t, me):
    me.build().close()
    me.study("gatto")
    path = wordpack.path_for("it", "en")
    other = me.without_gatto()
    was = Path(path).read_bytes()

    def fails(*_a):
        raise sqlite3.OperationalError("no such thing")
    with patch.object(wordown, "keep_words", fails):
        with me.look.raises(wordjobs.WordsJobError, "The words you study could not be copied"):
            wordjobs.install(other, "it", "en", built_on="another", built_by="x", made_at=1)
        t.eq(Path(path).read_bytes(), was, "a pack that came: the one here stays")
        with me.look.raises(RuntimeError, "The pack you have stays as it was"):
            me.build()
        t.eq(Path(path).read_bytes(), was, "a pack built here: the one before stays")
    t.eq([n for n in os.listdir(me.dirs["corpus"]) if "words.db" in n and n != "it-en.words.db" and not n.endswith(".lock")], [],
         "and nothing of the new one is left")


@test("1: a word studied that the new pack names and has no sentence of brings its own")
@on(Deck)
def _(t, me):
    me.build().close()
    me.study("gatto")
    other = os.path.join(me.tmp, "other.db")
    shutil.copy(wordpack.path_for("it", "en"), other)
    c = sqlite3.connect(other)
    c.execute("DELETE FROM sent WHERE key = 'gatto'")
    c.commit()
    c.close()
    wordjobs.install(other, "it", "en", built_on="another", built_by="x", made_at=1)
    t.ok(me.has("gatto"), "it has the sentences it had")
    with sqlite3.connect(wordpack.path_for("it", "en")) as c:
        t.eq([c.execute("SELECT COUNT(*) FROM %s WHERE key = 'gatto'" % x).fetchone()[0] for x in ("word", "trans")], [1, 1], "and is there once")


@test("3: a word put in a set of one's own and not studied yet is kept when the pack is replaced")
@on(Deck)
def _(t, me):
    me.build().close()
    s = wordstore.make_set("it", "en", "I miei", T0)
    sid = s.get("id") or s["set"]["id"]
    for w in ("gatto", "cane"):
        wordstore.put_in_set("it", "en", sid, w, now=T0)
    wordjobs.install(me.without_gatto(), "it", "en", built_on="another", built_by="x", made_at=1)
    t.ok(me.has("gatto"), "the word of the set is in the new pack")


@test("2: a sentence put away is known by what it says: it stays away when a chunk comes before it, and no other is silenced")
@on(Deck)
def _(t, me):
    me.build().close()
    wordown.refresh("it", "en")
    d = wordstore.pair_dir("it", "en")
    first, second = (x[0] for x in SF.BOOK_CHUNKS)
    ref = "chunk:%s:1" % SF.BOOK[0]
    # one reported now (the page sends what it shows, blanks and choices), one by a Parseh that kept the place alone
    wordstore.block("it", "en", ref, "Il ____ della nonna dorme vicino al fuoco. cane gatto", T0)
    film = "chunk:%s:0.0" % SF.GOOD[0]
    data = json.loads(Path(d, "blocked.json").read_text(encoding="utf-8"))
    t.eq(data["refs"].get(data["refs"][ref].get("key"), {}).get("said"), second, "a report keeps the sentence itself, whatever the page showed of it")
    t.eq(json.dumps(data, ensure_ascii=False).count(second), 1, "once")
    data["refs"][film] = {"at": "2026-12-01T10:00:00+00:00", "src": "Completa Il ____ del film salta sopra il muro alto. cane gatto"}
    Path(d, "blocked.json").write_text(json.dumps(data), encoding="utf-8")
    shutil.rmtree(os.path.join(me.dirs["books"], "italian", SF.BOOK[0]))
    SF.book(me.dirs["books"], rows=[("Il gatto nero entra dalla porta di casa.", "The black cat comes in by the front door.")] + SF.BOOK_CHUNKS)
    shutil.rmtree(os.path.join(me.dirs["videos"], "italian", SF.GOOD[0]))
    SF.video(me.dirs["videos"], *SF.GOOD, [("Il cane nero abbaia davanti alla porta.", "The black dog barks at the door.")] + SF.GOOD_CHUNKS)
    wordown.refresh("it", "en")
    c = me.open()
    now = wordstore._blocked_now(c, d)
    said = {r: s for r, s in c.execute("SELECT ref, src FROM sent WHERE source = 3")}
    away = {s for r, s in said.items() if r in now}
    t.ok(second in away, "the sentence reported stays away", sorted(away))
    t.ok(first not in away, "the one that has its number now is asked")
    t.ok(SF.GOOD_CHUNKS[0][0] in away, "so does one reported before its text was kept")
    page = wordstore.word_page("it", "en", "gatto")
    t.eq([x["src"] for x in page["sentences"] if x["blocked"]], [second], "the word's page marks the same")
    # another sentence reported under the same number: two reports, and both hold
    wordstore.block("it", "en", ref, "", T0)
    now = wordstore._blocked_now(c, d)
    t.eq({said[r] for r in now if r in said}, {first, second, SF.GOOD_CHUNKS[0][0]}, "two reports of one place are two")


@test("2: a sentence put away is not counted among those of its title the deck can ask")
@on(Deck)
def _(t, me):
    me.build().close()
    wordown.refresh("it", "en")
    was = {k: x["asked"] for k, x in me.rows().items()}
    wordstore.block("it", "en", "chunk:%s:1" % SF.BOOK[0], "", T0)
    t.eq({k: x["asked"] for k, x in me.rows().items()}, dict(was, **{BOOK: was[BOOK] - 1}), "one fewer in the book, and the same in the videos")


@test("4: a word that opens a line of dialogue or a quotation is listed among those the deck does not have")
@on(Deck)
def _(t, me):
    me.build().close()
    SF.book(me.dirs["books"], "dialogo", "Un dialogo", [
        ("« Volpi ovunque nel bosco! »", "Foxes everywhere in the wood!"), ("— Tartarughe lente nel prato.", "Slow turtles in the meadow."),
        ("“Farfalle gialle sul muro.”", "Yellow butterflies on the wall."), ("Lucertole verdi sul muro.", "Green lizards on the wall."),
        ("Il cane di Benedetta dorme.", "Benedetta's dog sleeps.")])
    wordown.refresh("it", "en")
    got = {x["word"].lower() for x in wordown.missing("it", "en", "book:dialogo")}
    t.ok({"volpi", "tartarughe", "farfalle", "lucertole"} <= got, "each of them", sorted(got))
    t.ok("benedetta" not in got, "a name in the middle of a sentence is still a name")
    t.eq([wordown._inside_a_sentence(x, True) for x in ("", "L'", "disse: ", "il ", "Jean-", "— ", "Basta. ", "¿", "il (")],
         [False, True, False, True, True, False, False, False, False], "what goes before a word, read")


@test("4: in a book, a capital after a sentence with no gloss begins a sentence")
@on(Deck)
def _(t, me):
    d = SF.book(me.dirs["books"], "misto", "Un libro misto", [("Il cane dorme nel prato", "The dog sleeps in the meadow"),
                                                              ("Volpi ovunque nel bosco.", "Foxes everywhere in the wood.")])
    p = Path(d, "ch1.tex")
    text = p.read_text(encoding="utf-8")
    at = text.index("\\ch{}{Volpi")
    first = lambda: [x[3] for x in wordpack.shelf_read({"kind": "book", "folder": d})]      # noqa: E731
    p.write_text(text[:at] + "\\chp{}{Poi tutto tace.}\n" + text[at:], encoding="utf-8")
    t.eq(first(), [True, True], "after one that ends")
    p.write_text(text[:at] + "\\chp{}{e poi}\n" + text[at:], encoding="utf-8")
    t.eq(first(), [True, None], "and after one that goes on it does not")


@test("5: a book or a video whose own file cannot be read keeps its sentences, and its row says why")
@on(Deck)
def _(t, me):
    me.build().close()
    wordown.refresh("it", "en")
    was = me.own()
    files = {BOOK: Path(me.dirs["books"], "italian", SF.BOOK[0], "book.json"),
             GOOD: Path(me.dirs["videos"], "italian", SF.GOOD[0], "video.json")}
    whole = {k: p.read_bytes() for k, p in files.items()}
    for p in files.values():
        p.write_bytes(p.read_bytes()[:20])
    t.eq(sorted(wordown.refresh("it", "en")), sorted(files), "both are looked at")
    t.eq(me.own(), was, "what was read of them stays in the deck")
    rows = me.rows()
    t.eq([rows.get(k, {}).get("state") for k in files], ["failed", "failed"], "their rows are there")
    t.eq([rows.get(k, {}).get("why") for k in files], ["its file %s is damaged. Put back a good copy of it" % p.name for p in files.values()], "and say why")
    t.eq(rows.get(BOOK, {}).get("title"), SF.BOOK[1], "under the title it had")
    t.eq(wordown.behind("it", "en"), 0, "it is not read over and over")
    for k, p in files.items():
        p.write_bytes(whole[k])
    wordown.refresh("it", "en")
    t.eq({x["state"] for x in me.rows().values()}, {"ready"}, "mended, they are as before")


@test("6: one title that cannot be read stops no other, and its row says why")
@on(Deck)
def _(t, me):
    me.build().close()
    SF.video(me.dirs["videos"], "rotto", "Un film rotto", [("Il cane dorme ROTTO nel prato verde.", "The dog sleeps in the meadow.")])
    p = Path(me.dirs["videos"], "italian", "rotto", "annotations.json")
    p.write_text(p.read_text(encoding="utf-8").replace("ROTTO", "\\ud800"), encoding="utf-8")       # half a character
    SF.book(me.dirs["books"], "nuovo", "Un libro nuovo", [("Il gatto guarda il cane da lontano.", "The cat watches the dog from afar.")])
    t.eq(me.went(wordown.refresh, "it", "en"), "", "the reading comes to its end")
    rows = me.rows()
    t.eq(tuple(rows[k]["state"] for k in ("video:rotto", "book:nuovo")), ("failed", "ready"), "the one is failed, the other read")
    t.ok(rows["video:rotto"]["why"], "with its reason")
    t.ok(("gatto", "chunk:nuovo:0") in me.own(), "and its sentences are in the deck")
    t.eq(wordown.behind("it", "en"), 0, "nothing is left to read")


@test("6: a full disk stops the reading: the pair says so, and goes on when there is room")
@on(Deck)
def _(t, me):
    me.build().close()
    def full(*_a):
        raise OSError(errno.ENOSPC, "No space left on device")
    with patch.object(wordown, "_put", full):
        wordown._read_or_say(("it", "en"))
        s = wordown.state("it", "en")
    t.eq((s["why"], s["busy"]), ("there is no room left on the disk", False), "the pair says it")
    t.eq({x["state"] for x in s["titles"]}, {"waiting"}, "its titles wait")
    wordown._read_or_say(("it", "en"))
    s = wordown.state("it", "en")
    t.eq((s["why"], {x["state"] for x in s["titles"]}), ("", {"ready"}), "asked again, they are read, and nothing is said any more")


@test("7: after a new pack Study says that the books are being read, and not that it is over")
@on(Deck)
def _(t, me):
    me.build().close()
    wordown.refresh("it", "en")
    me.build().close()
    c = sqlite3.connect(wordpack.path_for("it", "en"))
    c.execute("INSERT OR REPLACE INTO meta VALUES ('built', 'another day')")
    c.commit()
    c.close()
    ask = {"topic": BOOK, "only": "1"}
    me.background()
    r = wordstore.next("it", "en", ask, T0)
    t.eq((r["state"], r.get("reading")), ("done", True), "the book chosen is not in the deck yet")
    with patch.dict(wordown._FAILED, {("it", "en"): "no room"}):
        r = wordstore.next("it", "en", ask, T0)
        t.ok(not r.get("reading"), "where the reading stopped, nothing is promised")
        t.eq(r.get("why"), "no room", "and it says why the book is not there")
    wordown.refresh("it", "en")
    t.eq(wordstore.next("it", "en", ask, T0)["state"], "ok", "read, it is asked")
    r = wordstore.next("it", "en", {"topic": BOOK, "only": "1"}, T0, skip=["cane", "gatto"])
    t.ok(r["state"] == "done" and not r.get("reading"), "and the end is the end")


@test("7: a book chosen for study that left the shelf is chosen no more")
@on(Deck)
def _(t, me):
    me.build().close()
    wordown.refresh("it", "en")
    shutil.rmtree(os.path.join(me.dirs["books"], "italian", SF.BOOK[0]))
    wordown.refresh("it", "en")
    r = wordstore.next("it", "en", {"topic": BOOK, "only": "1"}, T0)
    t.eq((r["state"], "topic" in (r.get("filter") or {})), ("ok", False), "Study goes on with everything")


@test("8: in the app each title is put in place as it is read, so a stop costs one")
@on(Deck)
def _(t, me):
    import appmode
    me.build().close()
    real, read = wordown._read_title, []

    def one(deck, o, topic, items):
        if len(read) == 2:
            raise KeyboardInterrupt
        read.append(topic)
        return real(deck, o, topic, items)
    with patch.object(appmode, "on", lambda: True), patch.object(wordown, "_read_title", one), me.look.raises(KeyboardInterrupt, ""):
        wordown.refresh("it", "en")
    rows = me.rows()
    t.eq(sorted(k for k, x in rows.items() if x["chunks"]), sorted(read), "the two read are kept")
    t.eq({x["state"] for x in rows.values()}, {"waiting"}, "and not called ready: none of their sentences is chosen yet")
    with patch.dict(wordown._STATE, {"on": True, "busy": {("it", "en")}}):
        t.eq({me.rows()[k]["state"] for k in read}, {"reading"}, "nor while the rest is being done")
    me.background()
    c = me.open()
    t.ok(wordown.being_read(c, "it", "en", read[0]), "and known to be still without their sentences")
    left = []
    with patch.object(wordown, "_read_title", lambda deck, o, topic, items: left.append(topic) or real(deck, o, topic, items)):
        wordown.refresh("it", "en")
    t.eq(len(left), 1, "the next look reads the third alone")
    got, c = me.own(), me.open()
    t.ok(not wordown.being_read(c, "it", "en", read[0]), "and has them all")
    os.remove(wordown.path_for("it", "en"))
    wordown.refresh("it", "en")
    t.eq(got, me.own(), "with the same sentences as read in one go")


@test("8: choosing the sentences is put in place in steps too, and a stop in it loses a step")
@on(Deck)
def _(t, me):
    me.build().close()
    me.background()
    wordown.refresh("it", "en")
    SF.book(me.dirs["books"], "altro", "Un altro libro", [("Il gatto guarda il cane da lontano.", "The cat watches the dog from afar.")])
    real, calls = wordown._choose_again, []

    def few(deck, o, keys, titles, until=None):
        calls.append(len(keys))
        if len(calls) == 2:
            raise KeyboardInterrupt
        some = set(sorted(keys)[:1])
        real(deck, o, some, titles)
        return set(keys) - some
    with patch.object(wordown, "_choose_again", few), me.look.raises(KeyboardInterrupt, ""):
        wordown.refresh("it", "en")
    t.eq(wordown.behind("it", "en"), 1, "something is left, though every title is read")
    with patch.object(wordown, "_read_title", lambda *_a: 1 / 0), patch.object(
            wordown, "_choose_again", lambda *a: calls.append(len(a[2])) or real(*a)):
        wordown.refresh("it", "en")
    t.eq(calls[2:], [calls[0] - 1], "the next look chooses the rest alone, and reads no title again")
    got = me.own()
    os.remove(wordown.path_for("it", "en"))
    wordown.refresh("it", "en")
    t.eq(got, me.own(), "and the deck is the same as read in one go")
    deck = wordown.Deck(me.open(), "it", "en")
    deck.inside = {}
    o = sqlite3.connect(":memory:")
    o.executescript(wordown.SCHEMA)
    keys = {k for (k,) in me.open().execute("SELECT key FROM main.word")}
    many = keys | {"zz%d" % n for n in range(120)}
    rest = wordown._choose_again(deck, o, many, {}, time.monotonic() - 1)
    t.eq(len(rest), len(many) - 50, "past its time it stops, and says what is left")


@test("8: in the app what was chosen is put in place every two seconds of it, so stops that come often never begin it again")
@on(Deck)
def _(t, me):
    import appmode
    me.build().close()
    real, calls = wordown._choose_again, []

    def one(deck, o, keys, titles, until=None):
        calls.append((len(keys), until - time.monotonic()))
        if len(calls) == 2:
            raise KeyboardInterrupt
        some = set(sorted(keys)[:1])
        real(deck, o, some, titles)
        return set(keys) - some
    with patch.object(appmode, "on", lambda: True), patch.object(wordown, "_choose_again", one), me.look.raises(KeyboardInterrupt, ""):
        wordown.refresh("it", "en")
    t.ok(0 < calls[0][1] <= 2, "two seconds at a time", calls)
    got = me.own()
    t.ok(got, "the sentences of the first word are in the deck")
    with contextlib.closing(wordown._open("it", "en")) as c:
        m = dict(c.execute("SELECT key, value FROM meta"))
    t.ok({"inside", "votes", "shelf"} <= set(m), "with all that its readers ask of the file", sorted(m))
    del calls[:]
    with patch.object(wordown, "_choose_again", lambda *a: calls.append(len(a[2])) or real(*a)):
        wordown.refresh("it", "en")
    t.ok(calls and got < me.own(), "and the next start goes on from there")


@test("8: what was read before a stop can be asked before the next title is read, however long that one is")
@on(Deck)
def _(t, me):
    import appmode
    me.build().close()
    read, choose, did = wordown._read_title, wordown._choose_again, []

    def never_done(deck, o, topic, items):
        did.append(topic)
        if topic == GOOD:
            raise KeyboardInterrupt
        return read(deck, o, topic, items)

    def chosen(*a):
        did.append("choose")
        return choose(*a)
    with patch.object(appmode, "on", lambda: True), patch.object(wordown, "_read_title", never_done), patch.object(
            wordown, "_choose_again", chosen):
        for _i in range(2):
            with me.look.raises(KeyboardInterrupt, ""):
                wordown.refresh("it", "en")
    at = did.index(GOOD)
    t.ok(at and "choose" not in did[:at], "the first start reads, and is stopped in the long title", did)
    t.eq(did[at + 1], "choose", "the second chooses before it reads")
    t.ok(me.own() and not [r for _k, r in me.own() if SF.GOOD[0] in r], "so the titles that were read can be asked")
    t.eq(me.rows()[GOOD]["state"], "waiting", "and the long one is still to be read")


@test("8: a long title in a language without spaces gets further at every start: what was cut is not cut again")
@on(Deck)
def _(t, me):
    import appmode
    me.japanese(60)
    real, cut, stop = wordgen.build_pieces, [], [45]

    def piece(c, code, text, **kw):
        if "匹いる" in text:
            cut.append(text)
            if len(cut) == stop[0]:
                raise KeyboardInterrupt
        return real(c, code, text, **kw)
    with patch.object(appmode, "on", lambda: True), patch.object(wordown, "STEP_APP", -1), patch.object(wordgen, "build_pieces", piece):
        with me.look.raises(KeyboardInterrupt, ""):
            wordown.refresh("ja", "en")
        t.eq(wordown.behind("ja", "en"), 1, "the title is still to be read")
        del cut[:]
        stop[0] = 0
        wordown.refresh("ja", "en")
    t.eq(len(cut), 20, "the forty cut before the stop are not cut again")
    with contextlib.closing(wordown._open("ja", "en")) as c:
        got = c.execute("SELECT topic, place, src, words FROM chunk ORDER BY id").fetchall()
    t.eq(len(got), 60, "the whole title is there")
    os.remove(wordown.path_for("ja", "en"))
    wordown.refresh("ja", "en")
    with contextlib.closing(wordown._open("ja", "en")) as c:
        t.eq(c.execute("SELECT topic, place, src, words FROM chunk ORDER BY id").fetchall(), got, "as it is when read in one go")


@test("8: stopped again and again, each time sooner than one title takes, the reading comes to its end, the same as unbroken")
@on(Deck)
def _(t, me):
    import appmode
    me.japanese(200)
    me.japanese_video("va", [("猫が家に一匹いる。", "There is a cat in the house.")])
    real, choose, work = wordgen.build_pieces, wordown._choose_again, [0]

    def spend():
        """A text cut, or a word's sentences chosen: a start is ended by the system after 30 of them."""
        work[0] += 1
        if work[0] > 30:
            raise KeyboardInterrupt

    def one(deck, o, keys, titles, until=None):
        spend()
        some = set(sorted(keys)[:1])
        choose(deck, o, some, titles)
        return set(keys) - some

    def everything():
        with contextlib.closing(wordown._open("ja", "en")) as c:
            return [c.execute(q).fetchall() for q in (
                "SELECT topic, chunks, print, why, used FROM title ORDER BY topic", "SELECT topic, place, src, words FROM chunk ORDER BY topic, id",
                "SELECT key, ref, trans, src, dst, form, at FROM sent ORDER BY key, ref", "SELECT * FROM vote ORDER BY key, trans",
                "SELECT * FROM topic ORDER BY key, topic", "SELECT * FROM more ORDER BY key", "SELECT COUNT(*) FROM tochoose")]
    starts, asked = 0, []
    with patch.object(appmode, "on", lambda: True), patch.object(wordown, "STEP_APP", -1), patch.object(
            wordgen, "build_pieces", lambda *a, **k: spend() or real(*a, **k)), patch.object(wordown, "_choose_again", one):
        while starts < 40:
            starts, work[0] = starts + 1, 0
            try:
                wordown.refresh("ja", "en")
                break
            except KeyboardInterrupt:
                with contextlib.closing(wordown._open("ja", "en")) as c:
                    asked.append([c.execute("SELECT COUNT(*) FROM sent WHERE ref LIKE ?", ("chunk:%s:%%" % v,)).fetchone()[0] for v in ("va", "vja")])
    t.ok(6 < starts < 40, "it comes to its end, in more than a few starts", starts)
    t.ok([1 for small, big in asked if small and not big], "and the small title is asked while the long one is still being read", asked)
    got = everything()
    os.remove(wordown.path_for("ja", "en"))
    wordown.refresh("ja", "en")
    t.ok(len(got[2]) > 20, "there are sentences to compare", len(got[2]))
    t.eq(got, everything(), "with the same rows as in one go")


@test("8: the app's second process is told that it works for the app")
@on(Deck)
def _(t, me):
    import appmode
    import inproc
    import types
    said = []
    with patch.object(appmode, "on", lambda: True), patch.object(inproc, "way", lambda: "apart"), patch.object(
            inproc, "run_python", lambda _p, argv, **_k: said.append(json.loads(argv[2])) or types.SimpleNamespace(returncode=0, stdout="", stderr="")):
        wordown._read_apart(("it", "en"), ())
    me.put(patch.object(wordown, "_EACH", [False]))
    with patch.object(wordown, "refresh", lambda *_a, **_k: said.append(wordown._every_title()) or []):
        wordown._main(["it", "en", json.dumps(said[0]), "[]"])
    t.eq(said[1:], [True], "it puts each title in place")


@test("9: a pack replaced at the very moment it is looked at is not taken for the one before")
@on(Deck)
def _(t, me):
    me.build().close()
    path = wordpack.path_for("it", "en")
    old = wordown._ro(path)
    me.after(old.close)
    was = wordown.pack_print(old, path)
    new = os.path.join(me.tmp, "new.db")
    shutil.copy(path, new)
    c = sqlite3.connect(new)
    c.execute("INSERT OR REPLACE INTO meta VALUES ('built', 'another day')")
    c.commit()
    c.close()
    os.replace(new, path)
    wordown._PRINTS.clear()
    t.eq(wordown.pack_print(old, path), was, "what was open is the old pack")
    c = wordown._ro(path)
    me.after(c.close)
    t.ok(wordown.pack_print(c, path) != was, "and the new one is another")
    # the same while a shelf is read: what was made from the old one is not said to be the new one's
    shutil.copy(path, new)
    c = sqlite3.connect(new)
    c.execute("INSERT OR REPLACE INTO meta VALUES ('built', 'a third day')")
    c.commit()
    c.close()
    real_at, calls = wordown._at, []

    def at(p):
        calls.append(p)
        if len(calls) == 2 and os.path.exists(new):
            os.replace(new, path)           # between the file's times taken and written down
        return real_at(p)
    with patch.object(wordown, "_at", at):
        wordown.refresh("it", "en")
    t.ok(wordown.behind("it", "en"), "the next look reads the books for the new one")


@test("10: a dictionary of the gloss language installed later cuts the glosses of the books already read")
@on(Deck)
def _(t, me):
    spaces = wordown._with("it", "en")
    without = wordown._with("it", "zh")
    me.dictionary("zh", [(1, "猫", "noun", "cat", [])])
    t.ok(wordown._with("it", "zh") != without, "where the gloss language is written without spaces they are read again")
    me.dictionary("en", [(1, "cat", "noun", "cat", [])])
    t.eq(wordown._with("it", "en"), spaces, "and nowhere else")


@test("11: a pack is deleted at once while its books are read, and the reading ends with it")
@on(Deck)
def _(t, me):
    me.build().close()
    begun, whole = threading.Event(), []

    def slow(deck, o, topic, items):
        begun.set()
        for _i in range(20000):        # a long title
            deck.go_on()
        whole.append(topic)
        return set()
    with patch.object(wordown, "_read_title", slow):
        th = threading.Thread(target=wordown.refresh, args=("it", "en"))
        th.start()
        begun.wait(10)
        wordjobs.delete("it", "en")
        th.join(20)
    t.eq(whole, [], "the delete does not wait for a title to be read")
    t.eq([n for n in os.listdir(me.dirs["corpus"]) if "words.db" in n and not n.endswith(".lock") or "chunks" in n and not n.endswith(".lock")], [],
         "and nothing of the pack, nor of its books, is left")
    # the flag of a program that was killed stops nobody for long
    me.build().close()
    flag = wordown._flag(wordown.path_for("it", "en"))
    Path(flag).write_bytes(b"")
    os.utime(flag, (time.time() - 300,) * 2)
    t.eq(len(wordown.refresh("it", "en")), 3, "one left by a program killed is passed over")


@test("11: the reading of a real title looks whether it must end, and so does the choice of its sentences")
@on(Deck)
def _(t, me):
    me.build().close()
    deck = wordown.Deck(me.open(), "it", "en")
    deck.inside, asked = {}, []
    deck.go_on = lambda: asked.append(1)
    o = sqlite3.connect(":memory:")
    o.executescript(wordown.SCHEMA)
    touched = wordown._read_title(deck, o, BOOK, [(str(n), "Il cane numero %d corre." % n, "Dog number %d runs." % n, True) for n in range(60)])
    t.eq(len(asked), 3, "every twenty chunks")
    wordown._choose_again(deck, o, touched, {BOOK: "x"})
    t.ok(len(asked) > 3, "and among the words")


@test("12: a pair with no book of its own does not walk the shelf at every exercise")
@on(Deck)
def _(t, me):
    shutil.rmtree(me.dirs["books"])
    shutil.rmtree(me.dirs["videos"])
    os.makedirs(me.dirs["books"])
    os.makedirs(me.dirs["videos"])
    me.build().close()
    me.background()
    walked, real = [], wordpack.shelf_titles
    with patch.object(wordpack, "shelf_titles", lambda *a, **k: walked.append(a) or real(*a, **k)):
        for _i in range(5):
            wordstore.next("it", "en", {}, T0)
        t.eq(len(walked), 0, "five exercises, and it was not walked once")
        t.ok(("it", "en") in wordown._ASKED, "the background was asked to look")
        for _i in range(3):
            wordstore.next("it", "en", {"word": "nessuna"}, T0)
            wordown.any_title("it", "en")
        t.ok(len(walked) <= 1, "what is asked at the end of a session is remembered", len(walked))


@test("13: only the sentences of a video whose name holds an underscore")
@on(Deck)
def _(t, me):
    me.build().close()
    SF.video(me.dirs["videos"], "a_Bc-9xYz01", "Un film col trattino", SF.GOOD_CHUNKS)
    SF.video(me.dirs["videos"], "aXBc-9xYz01", "Un altro film", [("Il gatto beve sempre il latte fresco.", "The cat always drinks fresh milk.")])
    wordown.refresh("it", "en")
    c = me.open()
    t.eq(wordstore.shelf_keys(c, "aXBc-9xYz01"), {"gatto"}, "each has its own words")
    SF_words = {k for k, r in me.own(c) if r.startswith("chunk:a_Bc-9xYz01:")}
    t.eq(wordstore.shelf_keys(c, "a_Bc-9xYz01"), SF_words, "the one with the underscore too")
    shutil.rmtree(os.path.join(me.dirs["videos"], "italian", SF.GOOD[0]))
    wordown.refresh("it", "en")
    t.eq(wordstore.next("it", "en", {"topic": "video:a_Bc-9xYz01", "only": "1"}, T0)["state"], "ok", "and is asked from")


@test("minor: where the words a deck lacks cannot be told, the pair says so")
@on(Deck)
def _(t, me):
    t.ok(wordown.state("it", "en")["cannot_tell"] is False, "with no pack nothing is said")
    me.build().close()
    wordown.refresh("it", "en")
    t.ok(wordown.state("it", "en")["cannot_tell"] is False, "in a language with spaces they can")
    import test_wordpack as TP
    import corpus
    TP.make_corpus(corpus.path_for("ja", "en"), "ja", [("猫が庭で寝ている。", "The cat is sleeping in the garden."), ("犬が庭を走る。", "The dog runs in the garden.")] * 6)
    me.put(patch.object(wordown.Deck, "words_of", lambda self, text: [x for x in ("猫", "犬", "庭") if x in text]))
    d = Path(me.dirs["videos"], "japanese", "vja")
    d.mkdir(parents=True)
    (d / "video.json").write_text(json.dumps({"id": "vja", "title": "Ja", "language": "ja", "gloss": "en"}), encoding="utf-8")
    (d / "annotations.json").write_text(json.dumps({"video": "vja", "segments": [{"start": 0, "chunks": [{"fa": "猫と犬が庭にいる。", "en": "A cat and a dog are in the garden."}]}]}), encoding="utf-8")
    me.build("ja", "en").close()
    c = sqlite3.connect(wordpack.path_for("ja", "en"))
    c.execute("DROP TABLE phrase")
    c.commit()
    c.close()
    me.put(patch.object(lookup, "DICT_DIR", os.path.join(me.tmp, "none")))
    wordown.refresh("ja", "en")
    s = wordown.state("ja", "en")
    t.eq((s["cannot_tell"], [x["missing"] for x in s["titles"]]), (True, [0]), "Japanese with no dictionary and an older pack: they cannot")


@test("minor: a word only a book holds is kept through a second pack too, its books not read in between")
@on(Deck)
def _(t, me):
    me.build().close()
    wordown.refresh("it", "en")
    other, path = me.without_gatto(), wordpack.path_for("it", "en")
    c = sqlite3.connect(path)               # the pack changed since the books were read for it
    c.execute("INSERT OR REPLACE INTO meta VALUES ('built', 'another day')")
    c.commit()
    c.close()
    wordjobs.install(other, "it", "en", built_on="another", built_by="x", made_at=1)
    t.ok(me.has("gatto"), "the first new pack has it")
    os.remove(wordown.path_for("it", "en"))             # (as where the books began to be read again and were stopped)
    wordjobs.install(other, "it", "en", built_on="another", built_by="x", made_at=2)
    t.ok(me.has("gatto"), "and the second")


# ------------------------------------------------------------------ the second reading
def stopped(n=1):
    """wordown._put, and a stop right after the n-th file is in place."""
    real, left = wordown._put, [n]

    def put(tmp, path):
        real(tmp, path)
        left[0] -= 1
        if not left[0]:
            raise KeyboardInterrupt
    return patch.object(wordown, "_put", put)


@test("N1: a title ticked or unticked is followed whenever the reading is stopped")
@on(Deck)
def _(t, me):
    import appmode
    me.build().close()
    wordown.refresh("it", "en")
    for off, want in (([BOOK], False), ([], True)):
        wordstore.set_settings("it", "en", {"shelf_study": {"off": off}})
        # (something else is looked at too, a video saved again with nothing changed: that is put in place before the end)
        os.utime(Path(me.dirs["videos"], "italian", SF.GOOD[0], "annotations.json"), (2000 + len(off), 2000 + len(off)))
        with patch.object(appmode, "on", lambda: True), stopped(), me.look.raises(KeyboardInterrupt, ""):
            wordown.refresh("it", "en")
        with patch.object(appmode, "on", lambda: True):
            wordown.refresh("it", "en")
        t.eq(any(ref.startswith("chunk:%s:" % SF.BOOK[0]) for _k, ref in me.own()), want,
             "ticked again, its sentences are back" if want else "unticked, its sentences are out")
        t.eq(wordown.behind("it", "en"), 0, "nothing is left to follow")


@test("N2: an old report goes to the chunk its card showed, and to none where no chunk is that")
@on(Deck)
def _(t, me):
    me.build().close()
    wordown.refresh("it", "en")
    d = wordstore.pair_dir("it", "en")
    first, second = (x[0] for x in SF.BOOK_CHUNKS)
    at = {k: "chunk:%s:%d" % (SF.BOOK[0], k) for k in (0, 1)}
    lost = {"at": "2026-12-01T10:00:00+00:00", "src": "Traduci Una volpe ____ attraversa la strada di notte. rossa"}
    os.makedirs(d, exist_ok=True)
    Path(d, "blocked.json").write_text(json.dumps({"refs": {
        at[0]: {"at": "2026-12-01T10:00:00+00:00", "src": "Completa Il ____ della nonna dorme vicino al fuoco. cane gatto"}, at[1]: lost}}), encoding="utf-8")
    wordstore.settle_reports("it", "en")
    refs = json.loads(Path(d, "blocked.json").read_text(encoding="utf-8"))["refs"]
    t.eq(refs.get(refs[at[0]].get("key"), {}).get("said"), second, "the book has changed since: the report is of the chunk the card showed")
    t.eq(refs[at[1]], lost, "one that no chunk is stays as it was")
    now = {s for ref, s in me.open().execute("SELECT ref, src FROM sent WHERE source = 3") if ref in wordstore._blocked_now(me.open(), d)}
    t.ok(first not in now, "the good sentence at the reported place is asked", sorted(now))
    shows = [
        ("Persian", "می‌خواهم ____ بخرم. کتاب نان", "می‌خواهم کتاب بخرم.", "", True), ("Japanese", "猫と＿＿が庭にいる。犬", "猫と犬が庭にいる。", "", True),
        ("Chinese", "我喜欢喝茶。", "我喜欢喝茶。", "", True), ("Hindi", "मैं ____ पीता हूँ।", "मैं पानी पीता हूँ।", "", True),
        ("its words in another order", "fuoco al vicino", "vicino al fuoco", "", True), ("one word of it another", "Completa: Il cane dorme nel prato.", "Il gatto dorme nel prato.", "", False), ("its translation", "Scrivi: The cat sleeps.", "Il gatto dorme.", "The cat sleeps.", True),
        ("another sentence", "Il cane corre nel prato.", "Il gatto dorme nel letto.", "", False), ("Japanese, another", "鳥が空を飛ぶ。", "猫と犬が庭にいる。", "", False)]
    t.eq([(n, bool(wordstore._shows(wordstore._letters(card), src, dst))) for n, card, src, dst, _w in shows], [(x[0], x[4]) for x in shows], "what a card shows of a chunk")


@test("N4: a dictionary that changes takes no sentence away while the books are read again with it, in the app and on a computer")
@on(Deck)
def _(t, me):
    import appmode
    rows, entries = SF.corpus_and_dict()
    me.build().close()
    wordown.refresh("it", "en")
    was, real = me.own(), wordown._put
    for n, app in enumerate((True, False)):
        me.dictionary("it", entries + [(40 + n, "volpe", "noun", "fox", ["volpi"] * (n + 1))])
        os.utime(lookup.path_for("it"), (1000 + n, 1000 + n))
        seen = []

        def put(tmp, path):
            real(tmp, path)
            seen.append(len(me.own()))
        where = "in the app" if app else "on a computer"
        with patch.object(appmode, "on", lambda app=app: app), patch.object(wordown, "STEP", -1):
            with stopped(2), me.look.raises(KeyboardInterrupt, ""):
                wordown.refresh("it", "en")
            t.eq(me.own(), was, "%s: stopped in the middle, the deck has all it had" % where)
            t.ok(wordown.behind("it", "en") > 0, "%s: and the rest is known to be to do" % where)
            read = []
            with patch.object(wordown, "_put", put), patch.object(wordown, "_read_title", lambda deck, o, topic, items, f=wordown._read_title: read.append(topic) or f(deck, o, topic, items)):
                wordown.refresh("it", "en")
        t.ok(len(read) < 3, "%s: what was read before the stop is not read again" % where, read)
        t.ok(seen and min(seen) == len(was), "%s: nor has it less at any step" % where, seen)
        t.eq((me.own() == was, wordown.behind("it", "en")), (True, 0), "%s: at the end all is read" % where)
        t.eq([x for x in os.listdir(me.dirs["corpus"]) if "chunks" in x and not x.endswith(".lock")], ["it-en.chunks.db"], "%s: and one file is there" % where)


@test("N3: a damaged file of the books is made again, and stops no pack, no study and no page")
@on(Deck)
def _(t, me):
    me.build().close()
    me.study("gatto")
    other = me.without_gatto()
    wordown.refresh("it", "en")
    was, path = me.own(), wordown.path_for("it", "en")
    for name, go in (("Study", lambda: wordstore.next("it", "en", {"word": "cane"}, T0)["state"]),
                     ("the page", lambda: bool(wordown.state("it", "en")["titles"])),
                     ("the reading", lambda: bool(wordown.refresh("it", "en", again=[BOOK]))),
                     ("a pack that comes", lambda: wordjobs.install(other, "it", "en", built_on="another", built_by="x", made_at=1) and me.has("gatto") > 0)):
        # (its first tables can be read, as after a page or two was overwritten: nothing says so until a sentence is asked)
        with sqlite3.connect(path) as c:
            roots = [n for (n,) in c.execute("SELECT rootpage FROM sqlite_master WHERE tbl_name IN ('sent', 'chunk', 'has')")]
        c.close()
        me.damage(path, roots)
        got = []
        t.eq(me.went(lambda go=go: got.append(go())), "", "%s goes on" % name)
        t.ok(got and got[0], "%s: as it should" % name, got)
        wordown.refresh("it", "en")
        t.eq(me.own() >= was if name != "a pack that comes" else bool(me.own()), True, "%s: and the books are in the deck again" % name)


@test("N3: of a damaged pack what can be read of the words studied is kept, and where nothing can it is said what to do")
@on(Deck)
def _(t, me):
    me.build().close()
    me.study("gatto")
    me.study("cane")
    path, other = wordpack.path_for("it", "en"), me.without_gatto()
    with sqlite3.connect(other) as c:
        for x in ("word", "sent", "form"):
            c.execute("DELETE FROM %s WHERE key = 'cane'" % x)
    c.close()
    with sqlite3.connect(path) as c:
        c.execute("DELETE FROM word WHERE key = 'cane'")
        root = c.execute("SELECT rootpage FROM sqlite_master WHERE name = 'dentry'").fetchone()[0]
    c.close()
    me.damage(path, [root])
    part, told = os.path.join(me.tmp, "part.db"), []
    shutil.copy(other, part)
    t.eq(me.went(wordown.keep_words, part, "it", "en", told.append), "", "a part of it damaged: the new pack is made")
    with sqlite3.connect(part) as c:
        t.ok(c.execute("SELECT COUNT(*) FROM sent WHERE key = 'gatto'").fetchone()[0], "with the word that can be read")
        t.eq(json.loads(c.execute("SELECT value FROM meta WHERE key = 'kept'").fetchone()[0]), ["gatto"], "which it names")
    c.close()
    t.ok(len(told) == 1 and "1 of the words you study could not be read" in told[0], "and the one that cannot is counted", told)
    for pages, name in ((None, "all of it"), ("head", "its first page too")):
        me.damage(path)
        if pages:
            Path(path).write_bytes(b"\x5a" * 9000)
        was = Path(path).read_bytes()
        with me.look.raises(wordjobs.WordsJobError, "is damaged.*Delete the pack you have, then build it or fetch it again"):
            wordjobs.install(other, "it", "en", built_on="another", built_by="x", made_at=1)
        t.eq(Path(path).read_bytes(), was, "%s damaged: the new pack is not put in place, and it is said what to do" % name)
    wordjobs.delete("it", "en")
    wordjobs.install(other, "it", "en", built_on="another", built_by="x", made_at=1)
    t.eq(sorted(k for k in wordstore._schedules(wordstore.pair_dir("it", "en"))), ["cane", "gatto"], "deleted and fetched again, what was learned is there")


@test("5: a title broken before it was ever read is said, in the pairs it can be of, until it is mended")
@on(Deck)
def _(t, me):
    me.build().close()
    wordown.refresh("it", "en")
    d = SF.video(me.dirs["videos"], "vnew", "Un film nuovo", [("Il gatto del film dorme tutto il giorno.", "The cat in the film sleeps all day.")])
    p = Path(d, "video.json")
    whole = p.read_bytes()
    p.write_bytes(whole[:15])
    odd = Path(SF.video(me.dirs["videos"], "vodd", "Un film strano", SF.GOOD_CHUNKS), "video.json")
    odd.write_text(json.dumps(dict(json.loads(odd.read_text(encoding="utf-8")), language=5)), encoding="utf-8")
    for when in ("at once", "after it is looked at"):
        rows = me.rows()
        t.eq([(rows.get("video:" + k, {}).get("state"), rows.get("video:" + k, {}).get("why")) for k in ("vnew", "vodd")],
             [("failed", "its file video.json is damaged. Put back a good copy of it"), ("failed", "its file video.json names a language Parseh does not know")], "%s: one cut short, and one that names no language, are said" % when)
        wordown.refresh("it", "en")
    t.eq(wordown.behind("it", "en"), 0, "and not read over and over")
    t.eq([x["topic"] for x in wordown.state("ja", "en")["titles"]], [], "not in a pair of another language")
    p.write_bytes(whole)
    wordown.refresh("it", "en")
    t.eq((me.rows()["video:vnew"]["state"], me.rows()["video:vnew"]["title"]), ("ready", "Un film nuovo"), "mended, it is read")
    # one another pair has read is that pair's
    shutil.copy(wordpack.path_for("it", "en"), wordpack.path_for("it", "de"))
    p.write_bytes(whole[:15])
    t.ok("video:vnew" not in {x["topic"] for x in wordown.state("it", "de")["titles"]}, "broken again, it is not said where it never was")
    t.eq(me.rows()["video:vnew"]["title"], "Un film nuovo", "and where it was, it has its title")


@test("5: a book whose slug is not its folder's name keeps its sentences when its book.json breaks")
@on(Deck)
def _(t, me):
    me.build().close()
    d = Path(me.dirs["books"], "italian", SF.BOOK[0])
    d.rename(d.with_name("another-name"))
    wordown.refresh("it", "en")
    was, p = me.own(), d.with_name("another-name") / "book.json"
    p.write_bytes(p.read_bytes()[:20])
    wordown.refresh("it", "en")
    t.eq(me.own(), was, "they are in the deck")
    t.eq({k: (x["state"], x["title"]) for k, x in me.rows().items() if x["kind"] == "book"}, {BOOK: ("failed", SF.BOOK[1])}, "and its one row says why")


@test("N7: nothing on the shelf ends the background's work")
@on(Deck)
def _(t, me):
    me.build().close()
    did = []

    def broken():
        raise AttributeError("an odd file")

    def read(pair, again=(), titles=None):
        did.append(pair)
        if len(did) == 2:
            raise KeyboardInterrupt                     # (the thread's only end)
        wordown.wanted(*pair)
    me.background()
    shutil.copy(wordpack.path_for("it", "en"), wordpack.path_for("it", "de"))
    with patch.object(wordown, "_by_pair", broken), patch.object(wordown, "_read_or_say", read), patch.object(
            wordown, "_LOOK", [0.0, True]), me.look.raises(KeyboardInterrupt, ""):
        wordown._work()
    t.eq(len(did), 2, "the shelf could not be listed, and each pair is still looked at")
    odd = Path(SF.video(me.dirs["videos"], "vodd", "Un film strano", SF.GOOD_CHUNKS), "video.json")
    odd.write_text(json.dumps(dict(json.loads(odd.read_text(encoding="utf-8")), language=5)), encoding="utf-8")
    got = []
    t.eq(me.went(lambda: got.append(wordown._by_pair())), "", "a video whose language is a number is listed")
    t.eq([x["name"] for x in (got or [{}])[0].get(None, [])], ["vodd"], "among those that cannot be read")


@test("what is put in place is on the disk before it has its name")
@on(Deck)
def _(t, me):
    did = []
    for n in ("a", "b"):
        Path(me.tmp, n).write_text(n, encoding="utf-8")
    with patch.object(os, "fsync", lambda _n: did.append("flushed")), patch.object(os, "replace", lambda *_a: did.append("named")):
        wordown._put(os.path.join(me.tmp, "a"), os.path.join(me.tmp, "b"))
    t.eq(did, ["flushed", "named"], "the power may go between the two")


@test("7: a title that was never read says why to the Study that asks for it")
@on(Deck)
def _(t, me):
    me.build().close()
    SF.video(me.dirs["videos"], "rotto", "Un film rotto", [("Il cane dorme nel prato verde.", "The dog sleeps in the meadow.")])
    Path(me.dirs["videos"], "italian", "rotto", "annotations.json").write_text('{"segments": [', encoding="utf-8")
    wordown.refresh("it", "en")
    r = wordstore.next("it", "en", {"topic": "video:rotto", "only": "1"}, T0)
    t.eq((r["state"], r.get("why")), ("done", me.rows()["video:rotto"]["why"]), "the reason its row gives")
    t.ok(r.get("why"), "which is one")
