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
    t.eq(data["refs"][ref].get("said"), second, "a report keeps the sentence itself, whatever the page showed of it")
    data["refs"][film] = {"at": "2026-12-01T10:00:00+00:00", "src": "Il ____ del film"}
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
    t.eq(["cannot be read" in rows.get(k, {}).get("why", "") for k in files], [True, True], "and say why")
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
        t.ok(not wordstore.next("it", "en", ask, T0).get("reading"), "where the reading stopped, nothing is promised")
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
    t.eq(sorted(k for k, x in me.rows().items() if x["state"] == "ready"), sorted(read), "the two read are kept")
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
            inproc, "run_python", lambda _p, argv, **_k: said.append(json.loads(argv[2])) or types.SimpleNamespace(returncode=0, stderr="")):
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
