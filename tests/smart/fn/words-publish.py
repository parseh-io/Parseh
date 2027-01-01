# SPDX-License-Identifier: GPL-3.0-or-later
"""THE PUBLISHED FORM OF A PRACTICE PACK (lib/packpublish.py, a0.8.11): a pack the real builder makes, in a tree of the test's
own, split into the files that are published and joined again; what the guard refuses, each thing planted by itself; a table
left out that lets a computer's own list of sounds speak; and the pack tried as somebody who just got it would study it."""
import ast
import gzip
import json
import os
import re
import shutil
import sqlite3
import sys
from pathlib import Path
from unittest.mock import patch

from fn import test
import languages
import lookup
import owndict
import packpublish as pp
import scene
import soundlist
import test_written_words as TW
import wordgen
import wordpack
from test_soundlist import CSV
from test_wordpack import FA, FA_DICT, add_tables

W = scene.LOADED["words-rules"]
on = W.on
ROOT = Path(__file__).resolve().parents[3]
TOOLS = [{"key": "analyzer:udpipe", "name": "UDPipe", "as": "how each word of a sentence is read", "licence": "CC BY-NC-SA 4.0",
          "home": "https://ufal.mff.cuni.cz/udpipe"}]
NAMES = [("ادوارد دیروز به شیکاگو رفت.", "Edward went to the big city yesterday."),
         ("اتومبیل ادوارد در شیکاگو است.", "His car is in the big city."),
         ("من با اتومبیل به دهکده رفتم.", "I went to the village by car."),
         ("اتومبیل‌ها در شیکاگو هستند.", "The cars are in the big city."),
         ("دهکده ما خیلی بزرگ است.", "Our village is very big."),
         ("این دهکده یک کتابخانه دارد.", "This village has a library.")]


class Published(W.Tree):
    """Persian to English as the builder makes it with everything there is: the dictionary, the written entries, ARASAAC's
    words, WordNet's classes, and KaamelDict's rows."""

    def setUp(self):
        super().setUp()
        self.corpus("fa", "en", [r + (100 + i, 900 + i, "ann", "bob") for i, r in enumerate(
            TW.KAR + FA + TW.BA + NAMES + [("اه، این کار خیلی سخت است.", "Ugh, this work is very hard."), ("من هر روز کتاب می‌خوانم.", "I read a book every day.")])], numbers=True)
        self.dictionary("fa", TW.KAR_DICT + FA_DICT[6:7] + [(60, "دهکده", "noun", "village", ["دهکده‌هایمان"]),
                                                           (61, "اتومبیل", "noun", "car", []),
                                                           (62, "تهران", "name", "Tehran", []), (63, "اه", "intj", "ugh", [])])
        shutil.copy(str(ROOT / "data" / "written" / "source.json"), os.path.join(self.dirs["written"], "source.json"))
        with open(os.path.join(self.dirs["written"], "fa-en.written.tsv"), "w", encoding="utf-8") as fh:
            fh.write("\t".join(TW.HEADER) + "\n")
            for r in (TW.KAR_WRITTEN, TW.BA_WRITTEN):
                fh.write("\t".join(r.get(k, "") for k in TW.HEADER) + "\n")
        for name, doc in (("index.en.json", {"format": 1, "locale": "en", "words": {
                "10": [{"k": "book", "t": 2}], "11": [{"k": "house", "t": 2}], "12": [{"k": "car", "t": 2}]}}),
                          ("pictograms.json", {"format": 1, "pictograms": {
                              "10": {"f": 0, "c": ["object"]}, "11": {"f": 0, "c": ["building"]}, "12": {"f": 0}}})):
            Path(self.dirs["arasaac"], name).write_text(json.dumps(doc), encoding="utf-8")
        Path(self.dirs["mt"], "lexnames.en.json").write_text(json.dumps(
            {"source": "WordNet", "licence": "x", "built": "2026-12-03", "classes": {"house": ["noun.artifact"]}}),
            encoding="utf-8")
        self.put(patch.multiple(wordpack, RULE_WRITTEN_SENSES=True, RULE_WRITTEN_UNITS=True))
        self.after(soundlist._CONNS.__dict__.clear)
        Path(soundlist._download("fa.kaamel")).write_text(CSV, encoding="utf-8")
        soundlist.build("fa.kaamel", say=lambda *_a: None)

    def pack(self, asked=False):
        """The pack as it is built to be published, no list of sounds asked; or as a computer that has the list builds it."""
        p = os.path.join(self.tmp, "with.db" if asked else "without.db")
        if asked:
            self.build("fa", "en", sentence_model=False).close()
        else:
            with soundlist.not_asked():
                self.build("fa", "en", sentence_model=False).close()
        shutil.copy(wordpack.path_for("fa", "en"), p)
        return p

    def split(self, name="out", **kw):
        d = os.path.join(self.tmp, name)
        got = pp.split(self.pack(), d, "fa-en-2027-01-02", "a0.8.11", [{"id": "sentences", "sha256": "ab"}], TOOLS, **kw)
        return d, got

    def joined(self, got, **without):
        dest = os.path.join(self.tmp, "joined.db")
        said = pp.join(got["words"], dest, **{k: got[k] for k in ("pict", "sounds") if k not in without})
        return dest, {k: said[k] for k in ("pict", "sounds")}

    def read_by_the_list(self, got):
        """(sentence, place, word) of a word of the pack that only the list of sounds reads."""
        s, w = sqlite3.connect(got["sounds"]), sqlite3.connect(got["words"])
        place = {h: (at, n) for h, at, n in s.execute("SELECT src_h, at, len FROM listed")}
        got = [(src,) + place[wordgen.sentence_hash(src)] for (src,) in w.execute("SELECT DISTINCT src FROM sent ORDER BY src")
               if wordgen.sentence_hash(src) in place]
        s.close()
        w.close()
        src, at, n = got[0]
        return src, at, src[at:at + n]

    def planted(self, got, what, *sql):
        c = sqlite3.connect(got[what])
        for s in sql:
            c.execute(*(s if isinstance(s, tuple) else (s,)))
        c.commit()
        c.close()


def rows(path, but=()):
    """{table: its rows in their order} of a pack, meta a dictionary with `has` read."""
    c = sqlite3.connect(path)
    out = {t: c.execute("SELECT * FROM %s ORDER BY rowid" % t).fetchall() for (t,) in c.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name").fetchall() if t not in but}
    c.close()
    out["meta"] = {k: (json.loads(v) if k in ("has", "line_words") else v) for k, v in out["meta"]}
    return out


# what a joined pack says and a built one does not, and the other way round
MORE = ("published", "credits", "parts", "shelf", "shelf_off", "shelf_read", "shelf_kept")


@test("a pack to publish: split and joined again it is the pack a computer with everything builds")
@on(Published)
def _(t, me):
    _d, got = me.split()
    dest, said = me.joined(got)
    t.eq(said, {"pict": True, "sounds": True}, "both parts are joined")
    a, b = rows(me.pack(asked=True)), rows(dest)
    t.ok(a["pict"] and a["listed"] and a["dsound"] and a["wentry"] and a["leftout"],
         "the pack of this test holds pictures, a list's sounds, written entries and words left out",
         {k: len(v) for k, v in a.items()})
    for name in pp.MADE_HERE:
        t.ok(b.pop(name), "%s: what a device with no dictionary could not know is in the published one alone" % name)
    for name in sorted(set(a) | set(b)):
        if name != "meta":
            t.eq(b.get(name), a.get(name), "the table %s is the same, row by row" % name)
    for d in (a, b):
        for k in MORE:
            d["meta"].pop(k, None)
        d["meta"]["has"].pop("chunks", None)
        d["meta"]["has"].get("topics_by", {}).pop("shelf", None)
        d["meta"]["model"] = {k: v for k, v in json.loads(d["meta"]["model"]).items() if k not in ("asked", "seconds")}
    for k in sorted(set(a["meta"]) | set(b["meta"])):
        t.eq(b["meta"].get(k), a["meta"].get(k), "and so is what it says of itself, `%s`" % k)


@test("a pack to publish: nothing of ARASAAC, of a list or of a translator is in the words' file, and the tables are gone")
@on(Published)
def _(t, me):
    d, got = me.split()
    w, p, s = rows(got["words"]), rows(got["pict"]), rows(got["sounds"])
    for name in pp.LEFT_TABLES:
        t.eq(name in w, False, "the table %s is dropped, not emptied" % name)
    t.eq({r[2] for r in w["topic"]} & {"arasaac"}, set(), "no topic of ARASAAC's among the words")
    t.eq({r[2] for r in p["topic"]}, {"arasaac"}, "they are beside the pictures")
    t.eq((w["meta"]["has"]["pictograms"], "pictures_by_meaning" in w["meta"]["has"]), (False, False),
         "the words' file promises no pictures")
    t.eq(p["meta"]["licence"], "CC BY-NC-SA 4.0", "the pictures' file says its own licence")
    t.has(s["meta"]["licence"], "GPL", "and the sounds' file its own")
    credits = {c["key"] for c in json.loads(w["meta"]["credits"])}
    t.eq(credits, {"tatoeba", "wiktionary", "wordnet", "written", "concepts", "analyzer:udpipe"},
         "the credits name what is in the file, and nothing else")
    t.eq(pp.guard(d), [], "and the guard finds nothing against it")


@test("a pack to publish: made twice from the same pack, each file is the same byte for byte")
@on(Published)
def _(t, me):
    _d, a = me.split("one")
    _d, b = me.split("two")
    for k in ("words", "pict", "sounds"):
        t.eq(Path(b[k]).read_bytes() == Path(a[k]).read_bytes(), True, "the file of %s" % k)
    x, y = pp.pressed(a["words"]), pp.pressed(b["words"])
    t.eq(x, y, "and compressed they are the same too")
    t.ok("packed" in x and x["packed"]["bytes"] < x["bytes"] * 2 / 3, "this one is worth compressing", x)
    with gzip.open(a["words"] + ".gz") as z:
        t.eq(z.read() == Path(a["words"]).read_bytes(), True, "and comes back whole")


@test("a pack to publish: a part missing or damaged leaves a whole pack without it")
@on(Published)
def _(t, me):
    _d, got = me.split()
    dest, said = me.joined(got, pict=1, sounds=1)
    t.eq(said, {"pict": False, "sounds": False}, "neither is in it")
    a = rows(dest)
    t.eq(a["pict"], [], "the table of pictures is there and empty: a reader asks it")
    t.eq("listed" in a, False, "the table of a list's sounds is not: an empty one would say that the list was asked")
    t.eq(json.loads(a["meta"]["parts"])["pict"], "", "it says what was left out")
    Path(got["pict"]).write_bytes(Path(got["pict"]).read_bytes()[:3000])
    shutil.copy(got["words"], got["sounds"])
    dest, said = me.joined(got)
    t.eq(said, {"pict": False, "sounds": False}, "a cut file and another file in a part's place are both left out")
    c = sqlite3.connect(dest)
    c.row_factory = sqlite3.Row
    ex = wordgen.make(c, "کتاب", None, {"lang": "fa", "gloss": "en"}, set(), "s")
    c.close()
    t.ok(ex and ex["markdown"], "and an exercise can be made of it")
    Path(got["words"]).write_bytes(b"not a pack")
    try:
        pp.join(got["words"], dest)
        t.ok(False, "a damaged file of words is refused")
    except pp.PublishError as e:
        t.has(str(e), "damaged", "a damaged file of words is refused")


@test("a pack to publish: a dropped table lets a computer's own list of sounds speak")
@on(Published)
def _(t, me):
    _d, got = me.split()
    src, at, word = me.read_by_the_list(got)

    def heard(**without):
        dest, _said = me.joined(got, **without)
        c = sqlite3.connect(dest)
        listed = wordgen.pack_listed(c, src)
        c.close()
        return wordgen.list_sound("fa", word, at, listed=listed)
    says = soundlist.listed("fa", word)["sound"]
    t.eq((heard(sounds=1) or {}).get("sound"), says, "without the sounds' file the computer's own list says the word")
    os.unlink(soundlist.path_for("fa.kaamel"))
    soundlist._CONNS.__dict__.clear()
    t.eq(heard(sounds=1), None, "a device with no list hears nothing of it")
    t.eq((heard() or {}).get("sound"), says, "and with the sounds' file it does")


@test("a pack to publish: a device that fetched the list, and has no dictionary, makes the same pack as with our file")
@on(Published)
def _(t, me):
    _d, got = me.split()
    one, other, none = (os.path.join(me.tmp, n) for n in ("file.db", "list.db", "none.db"))
    a = pp.join(got["words"], one, got["pict"], got["sounds"])
    os.makedirs(os.path.join(me.tmp, "device", "dict"))
    shutil.copy(soundlist.path_for("fa.kaamel"), os.path.join(me.tmp, "device", "dict"))
    with patch.object(lookup, "DICT_DIR", os.path.join(me.tmp, "device", "dict")):
        t.eq(lookup.available("fa"), False, "the device has no dictionary")
        b = pp.join(got["words"], other, got["pict"], from_list=True)
        os.unlink(soundlist.path_for("fa.kaamel"))
        soundlist._CONNS.__dict__.clear()
        n = pp.join(got["words"], none, got["pict"], from_list=True)
    t.eq((a["sounds"], b["sounds"], n["sounds"]), (True, True, False), "the file's, the list's, and neither")
    t.ok(sqlite3.connect(one).execute("SELECT 1 FROM listed WHERE stem != ''").fetchone(), "the list read a word through its ending too")
    by_list, by_file = pp.rows_say(other), pp.rows_say(one)
    t.eq([x for x in by_file if by_file[x] != by_list.get(x)], [], "the two packs say the same, every row of every table")
    parts = [json.loads(sqlite3.connect(x).execute("SELECT value FROM meta WHERE key = 'parts'").fetchone()[0])["sounds"]
             for x in (one, other, none)]
    t.eq(parts, [pp.sha256_of(got["sounds"]), pp.FROM_LIST, ""], "and where each had its sounds: our file, the list, nowhere")
    with open(other, "r+b") as f:                          # the version of the SQLite that wrote it, in the file's header
        f.seek(96)
        f.write(b"\0\x2e\x1e\x01")
    t.eq(pp.rows_say(other), by_list, "another SQLite's file says the same, though its bytes differ")
    with sqlite3.connect(other) as c:
        c.execute("UPDATE listed SET sound = 'x' WHERE rowid = 1")
    t.eq([x for x in by_list if by_list[x] != pp.rows_say(other)[x]], ["listed"], "and one sound changed is seen")
    t.eq(b["unsaid"], a["unsaid"], "and say the same of what has no sound")
    w, heads = a["unsaid"], {h for (h,) in sqlite3.connect(one).execute(
        "SELECT w.head FROM word w WHERE NOT EXISTS (SELECT 1 FROM dentry d WHERE d.key = w.key AND d.sound != '')")}
    t.eq((w["without"], sum(w["why"].values())), (len(heads), len(heads)), "every word with no sound is counted, each with its reason")
    t.ok(set(w["examples"]) <= heads and w["examples"], "and named", w)
    t.eq("no_list" in w["why"], False, "the list was there: a word it lacks is one it lacks")
    t.ok(n["unsaid"]["why"].get("no_list") and n["unsaid"]["without"] > w["without"]
         and n["unsaid"]["line"]["without"] > w["line"]["without"],
         "without a list more words have none, and it says that no list is here", n["unsaid"])
    t.eq(set(n["unsaid"]["why"]) <= set(pp.NO_SOUND), True, "each reason has its words")
    said = pp.unsaid_said(w)
    t.has(said, "%d have none: %d, the list does not have it" % (w["without"], w["why"]["not_in_list"]), "said in words, each reason with its number")
    t.has(said, w["examples"][0], "and the commonest of them named")


@test("a pack to publish: what a device with no dictionary could not know of its words and sentences is in it")
@on(Published)
def _(t, me):
    _d, got = me.split()
    dest, _said = me.joined(got, sounds=1)
    c = sqlite3.connect(dest)
    form = wordgen.fold("دهکده‌هایمان", "fa")
    t.eq(c.execute("SELECT 1 FROM form WHERE form = ?", (form,)).fetchone(), None, "a form no sentence of the pack has")
    t.eq(c.execute("SELECT key FROM dform WHERE form = ?", (form,)).fetchall(), [("دهکده",)], "is still known to be the word's")
    t.eq(c.execute("SELECT COUNT(*) FROM dform d JOIN form f ON f.form = d.form AND f.key = d.key").fetchone()[0], 0,
         "and none is there twice")
    n = 0
    for (src,) in c.execute("SELECT DISTINCT src FROM sent ORDER BY src").fetchall():
        drawn = wordgen._sentence_reading("fa", src, readings=wordgen.pack_readings(c, src), ezafe=wordgen.pack_ezafe(c, src),
                                          choice=wordgen.pack_choice(c, src), listed=wordgen.NO_LIST,
                                          other=wordpack.other_sides("fa", c).get(src))[1]
        row = c.execute("SELECT words FROM line WHERE src_h = ?", (wordgen.sentence_hash(src),)).fetchone()
        want = [[a, b - a, said or ""] for a, b, said in drawn]
        if any(w[2] for w in want):
            n += 1
            t.eq(json.loads(row[0]), want, "the line under “%s” is the one a card draws" % src[:20])
        else:
            t.eq(row, None, "no line where nothing says a word")
    t.ok(n > 3, "some sentences have a line", n)
    c.close()


# ---------------------------------------------------------------- the guard: each forbidden thing, by itself

def origin(**kw):
    return json.dumps(dict({"source": "tatoeba", "licence": "CC BY 2.0 FR"}, **kw))


MOE = "Revised Mandarin Chinese Dictionary"
PLANTED = (
    ("a source nobody has read", "words", [("UPDATE sent SET origin = ? WHERE id = 1", (origin(collection="newcorpus", licence="CC0"),))],
     r"“newcorpus” \(CC0\), a source nobody has read"),
    ("a source whose licence changed", "words", [("UPDATE sent SET origin = ? WHERE id = 1", (
        origin(collection="mizan", licence="CC BY-NC 4.0"),))], r"Mizan, through OPUS now says its licence is “CC BY-NC 4\.0”"),
    ("a sentence with no licence", "words", [("UPDATE sent SET origin = '{\"source\": \"tatoeba\"}' WHERE id = 1",)],
     r"Tatoeba now says its licence is “nothing”"),
    ("a source that may be carried only whole, in a sentence", "words", [("UPDATE sent SET origin = ? WHERE id = 1", (
        origin(name=MOE),))], MOE),
    ("the same by its key, as a topic", "words", ["INSERT INTO topic VALUES ('کتاب', 'x', 'zh.moe')"], MOE),
    ("the same as a written entry", "words", ["INSERT INTO wentry VALUES ('کتاب', 'zh.moe:4', 9, 'x', '', 'x', '', '[]', '')"], MOE),
    ("a sentence of somebody's own book", "words", ["UPDATE sent SET ref = 'chunk:my-book:3' WHERE id = 1"],
     r"1 sentence of somebody's own books"),
    ("a sentence of the kind of one's own books", "words", ["UPDATE sent SET source = 3 WHERE id = 1"], r"somebody's own books"),
    ("a topic of somebody's own video", "words", ["INSERT INTO topic VALUES ('کتاب', 'video:abc', 'video:abc')"],
     r"somebody's own book or video \(video:abc\)"),
    ("the record of a shelf", "words", ["INSERT INTO meta VALUES ('shelf', '{}')"], r"which books and videos somebody has"),
    ("a path of a computer, in a record", "words", ["INSERT OR REPLACE INTO meta VALUES ('check', '{}')",
                                                    "INSERT OR REPLACE INTO meta VALUES ('core', '\"/home/ann/Parseh/x\"')"],
     r"names a folder of somebody's computer, in its record `core`"),
    ("a path of Windows, in a sentence's origin", "words", [("UPDATE sent SET origin = ? WHERE id = 1", (
        origin(link="C:\\Users\\ann\\x"),))], r"1 of its sentences name a folder"),
    ("the pictures", "words", ["CREATE TABLE pict (key TEXT, pid INTEGER)"], r"`pict`: the pictograms belong in the file of pictures"),
    ("ARASAAC's topics", "words", ["INSERT INTO topic VALUES ('کتاب', 'object', 'arasaac')"], r"1 topics of ARASAAC's"),
    ("a list's sounds", "words", ["CREATE TABLE listed (x)"], r"`listed`: the sounds of a list belong in the file of sounds"),
    ("whose sound an entry has", "words", ["CREATE TABLE dsound (x)"], r"`dsound`"),
    ("a translator's readings", "words", ["CREATE TABLE machine (x)"], r"`machine`: readings made by a translator are never published"),
    ("a table of a later Parseh", "words", ["CREATE TABLE later (x)"], r"`later`: a table nobody has read"),
    ("a record of a later Parseh", "words", ["INSERT INTO meta VALUES ('later', 'x')"], r"the record `later`: nobody has read it"),
    ("written entries of a source unknown", "words", ["UPDATE wentry SET wid = 'fa.other:1'"], r"a source nobody knows \(fa\.other\)"),
    ("a written entry that quotes one's own book", "words", ["UPDATE wentry SET example = '{\"ref\": \"chunk:b:1\"}'"],
     r"quotes a sentence of a source nobody knows"),
    ("credits that leave a source out", "words", ["UPDATE meta SET value = '[]' WHERE key = 'credits'"],
     r"its credits do not name Tatoeba \(CC BY 2\.0 FR\)"),
    ("an analyzer that is not credited", "words", ["UPDATE meta SET value = '[]' WHERE key = 'credits'",
                                                   "INSERT INTO ezafe VALUES (1, 2)"], r"an analyzer read its sentences \(the table `ezafe`\)"),
    ("the sentence model, not credited", "words", ["INSERT OR REPLACE INTO meta VALUES ('model', '{\"used\": true}')"], r"its credits do not name it"),
    ("a file of another build", "pict", ["UPDATE meta SET value = replace(value, '2027-01-02', '2027-01-01') WHERE key = 'published'"],
     r"not of one build"),
    ("pictures under another licence", "pict", ["UPDATE meta SET value = 'CC0' WHERE key = 'licence'"], r"ARASAAC now says its licence is “CC0”"),
    ("pictures without the credit", "pict", ["UPDATE meta SET value = '' WHERE key = 'credit'"], r"does not carry ARASAAC's credit"),
    ("another's topics beside the pictures", "pict", ["INSERT INTO topic VALUES ('x', 'x', 'wiktionary')"], r"topics of “wiktionary”"),
    ("sounds of a list not declared", "sounds", ["UPDATE listed SET source = 'other', name = 'Other'"], r"sounds of “Other”, a list Parseh does not declare"),
    ("sounds under another licence", "sounds", ["UPDATE meta SET value = 'CC0' WHERE key = 'licence'"], r"its licence \(CC0\) is not the one its list has"),
)



@test("a pack to publish: each thing that may not be published, planted by itself, is refused and named")
@on(Published)
def _(t, me):
    d, got = me.split()
    t.eq(pp.guard(d), [], "nothing is against the files as they were made")
    clean = {k: Path(got[k]).read_bytes() for k in got}
    for what, where, sql, said in PLANTED:
        me.planted(got, where, *sql)
        bad = pp.guard(d)
        t.ok(any(re.search(said, x) for x in bad), "%s: refused, and named" % what, bad)
        Path(got[where]).write_bytes(clean[where])
    has = json.loads(rows(got["words"])["meta"]["credits"]) and rows(got["words"])["meta"]["has"]
    for k, v, said in (("pictograms", "en", r"promises pictures \(its figure `pictograms`\)"), ("sound_lists", [1], r"names a list of sounds"),
                       ("chunks", {}, r"somebody's own books it holds"), ("later", 1, r"the figure `later`: nobody has read it")):
        me.planted(got, "words", ("UPDATE meta SET value = ? WHERE key = 'has'", (json.dumps(dict(has, **{k: v})),)))
        bad = pp.guard(d)
        t.ok(any(re.search(said, x) for x in bad), "a figure it may not hold (%s): refused, and named" % k, bad)
        Path(got["words"]).write_bytes(clean["words"])
    home = os.path.expanduser("~")
    me.planted(got, "words", ("UPDATE word SET gloss = ? WHERE rank = 1", (home + "/x",)))
    me.planted(got, "words", "INSERT OR REPLACE INTO meta VALUES ('made_of', '{\"rules\": \"0123456789ab\", \"sounds\": \"\"}')")
    me.planted(got, "words", "INSERT OR REPLACE INTO meta VALUES ('corpus_cut', '2')")
    t.eq([x for x in pp.guard(d) if "made_of" in x or "corpus_cut" in x], [], "what it was made with, in digests, may be published")
    me.planted(got, "words", "UPDATE meta SET value = '{\"rules\": \"my notes\"}' WHERE key = 'made_of'")
    me.planted(got, "words", "UPDATE meta SET value = 'mine' WHERE key = 'corpus_cut'")
    t.eq(len([x for x in pp.guard(d) if "`made_of`" in x or "`corpus_cut`" in x]), 2, "and anything else put there is refused")
    t.ok(any("names a folder of this computer" in x for x in pp.guard(d)), "this computer's own folders, wherever they are", pp.guard(d))
    Path(got["words"]).write_bytes(clean["words"])
    os.unlink(got["pict"])
    t.ok(any("fa-en.pict.db is missing" in x for x in pp.guard(d)), "a file that is missing is named", pp.guard(d))
    Path(got["pict"]).write_bytes(clean["pict"][:4000])
    t.ok(any("fa-en.pict.db is damaged" in x for x in pp.guard(d)), "and one that is damaged", pp.guard(d))


@test("a pack to publish: the source that may be carried only whole is known by its own record, not by a list here")
@on(Published)
def _(t, me):
    never = pp.never_derived()
    t.ok(never, "there is one")
    for code in owndict.languages_with():
        for x in owndict.fetched(code):
            key = "%s.%s" % (code, x["key"])
            t.eq(key in never, x.get("derive") is False, key)


@test("a pack to publish: one built with a list of sounds on is not split")
@on(Published)
def _(t, me):
    try:
        pp.split(me.pack(asked=True), os.path.join(me.tmp, "x"), "fa-en-2027-01-02")
        t.ok(False, "it is refused")
    except pp.PublishError as e:
        t.has(str(e), "built with a list of sounds on", "it is refused, and says why")


@test("a pack to publish: every table and figure the builder writes is known to the guard")
def _(t):
    """A table, a record or a figure added to the builder is read by somebody before a pack that holds it is published."""
    c = sqlite3.connect(":memory:")
    c.executescript(wordpack.SCHEMA)
    for (name,) in c.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall():
        t.ok(name in pp.WORDS_TABLES or name in pp.LEFT_TABLES, "the table `%s` is in packpublish's WORDS_TABLES or LEFT_TABLES" % name)
    c.close()
    code = Path(wordpack.__file__).read_text(encoding="utf-8")
    known = set(pp.HAS) | set(pp.HAS_PICT) | set(pp.HAS_SOUNDS) | set(pp.HAS_LEFT)
    figures = set(re.findall(r'self\.has\["(\w+)"\]\s*(?:=|\[)', code))
    t.ok(len(figures) > 30, "the builder's figures are found", sorted(figures))
    for name in sorted(figures):
        t.ok(name in known, "the figure `%s` is in packpublish's HAS, or in another of its lists" % name)


@test("a pack to publish: tried as somebody who just got it would study it, every way it is asked")
@on(Published)
def _(t, me):
    d, got = me.split()
    before = (wordpack.CORPUS_DIR, lookup.DICT_DIR)
    said = pp.tried(d, "fa-en", os.path.join(me.tmp, "empty"), per_way=20)
    t.eq(said["faults"], [], "nothing is wrong with it")
    t.ok(said["unsaid"]["without"] > said["unsaid_with"]["without"], "it says how many words have no sound, and how many with the list", said)
    t.ok(said["made"] >= 100, "a hundred exercises at least", said)
    t.eq(sorted(said["kinds"]), sorted(wordgen.FORMS.values()), "of every kind there is")
    t.eq(len(said["examples"]), 10, "ten of them in words")
    t.eq([x for x in said["examples"] if not (x["word"] and x["text"])], [], "each with its word and its text")
    t.eq((wordpack.CORPUS_DIR, lookup.DICT_DIR), before, "and Parseh's own folders are as they were")
    me.planted(got, "words", "UPDATE sent SET at = 400, form = ''")
    with patch.object(wordgen, "make", side_effect=KeyError("trans")):
        bad = pp.tried(d, "fa-en", os.path.join(me.tmp, "empty2"), per_way=4)
    t.ok(any("stops with KeyError" in x for x in bad["faults"]), "an exercise that stops is said, with its word", bad["faults"][:3])


@test("a pack to publish: run as a program of its own, as pack.py runs it, it finds every part of Parseh it asks for")
def _(t):
    asked = set()
    for name in ("packbuild", "packpublish"):
        for x in ast.walk(ast.parse((ROOT / "lib" / (name + ".py")).read_text(encoding="utf-8"))):
            asked |= {a.name.split(".")[0] for a in x.names} if isinstance(x, ast.Import) else \
                {x.module.split(".")[0]} if isinstance(x, ast.ImportFrom) and x.module else set()
    t.ok("ytpages" in asked and "wordpack" in asked, "what the two import is read", sorted(asked))
    t.eq(sorted(m for m in asked if m not in sys.stdlib_module_names
                and not any(Path(p, m + ".py").is_file() for p in pp.PLACES)), [], "nothing of it is outside the folders they look in")


@test("a pack to publish: the same words from the same sources say the same, on another day")
@on(Published)
def _(t, me):
    d, got = me.split("one")
    a = pp.content_of(d, "fa-en")
    me.planted(got, "words", "UPDATE meta SET value = '2031-01-01' WHERE key = 'built'")
    t.eq(pp.content_of(d, "fa-en"), a, "another date is the same pack")
    me.planted(got, "words", "UPDATE word SET gloss = 'x' WHERE rank = 1")
    t.ok(pp.content_of(d, "fa-en") != a, "another meaning is another pack")
    f = pp.figures(d, "fa-en")
    t.eq((f["words"], f["pictures"], f["format"]), (len(rows(got["words"])["word"]), len({r[0] for r in rows(got["pict"])["pict"]}),
                                                    wordpack.PACK_FORMAT), "its figures are those of its files")
