# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT GOES TO OTHER PEOPLE FROM THE WORDS DOOR, AND WHAT COMES IN (a0.8.11; lib/wordsexport.py, docs/words-files.md): one person's
computer is "ann", the other's "bob", each a folder of its own with its own pack or none."""
import contextlib
import io
import json
import os
import re
import sqlite3
import zipfile
from datetime import timedelta

from fn import test
import owndict
import scene
import wordgen
import words_fixture
import wordpack
import wordsbackup
import wordsentences
import wordsexport
import wordspage
import wordstore

W = scene.LOADED["words-rules"]
on, T0 = W.on, W.T0
PAIR = ("it", "en")
OWN = {"src": "Il cane dorme qui.", "dst": "The dog sleeps here.", "words": [
    {"at": 3, "len": 4, "key": "cane", "meaning": "dog", "ties": [[4, 3]]}, {"at": 14, "len": 3, "meaning": "here", "ties": [[15, 4]]}]}
FIX = {"key": "cane", "trans": "dog", "head": "cane", "was": "dog", "now": "hound", "outcome": "changed", "by": "assistant", "level": "doubted",
       "why": "It is a hound.", "class": "choice", "at": "2026-01-01T10:20:30+00:00"}      # as lib/wordfixes.py writes them
TATOEBA = {"src": "Mio fratello ha un cane piccolo.", "dst": "My brother has a small dog.",
           "words": [{"at": 19, "len": 4, "key": "cane", "meaning": "dog", "ties": [[23, 3]]}]}
VIDEO = {"src": "un topo molto piccolo e grigio", "dst": "a very small grey mouse",
         "words": [{"at": 3, "len": 4, "key": "topo", "meaning": "mouse", "ties": [[18, 5]]}]}


class Two(W.Store):
    def setUp(self):
        super().setUp()
        self.at("ann", words_fixture.italian)

    def at(self, name, pack=None, pair=PAIR):
        for mod, attr, sub in ((wordstore, "WORDS_DIR", "words"), (wordpack, "CORPUS_DIR", "corpus")):
            setattr(mod, attr, os.path.join(self.tmp, name, sub))
        wordstore._SCHED.clear()
        wordstore._PACKS.clear()
        if pack:
            pack(wordpack.path_for(*pair)).close()

    def ann(self):
        """Ann has made one of everything, and studies (two of her own words are the first asked)."""
        wordstore.add_confirm(*PAIR, "zanzara", "mosquito", sentence="Una zanzara nella camera.", now=T0, own=True)
        wordstore.add_confirm(*PAIR, "uva", "raisins (my own)", now=T0, own=True)
        self.study(T0, n=4)
        wordstore.set_settings(*PAIR, {"new_per_day": 9})
        wordstore.block(*PAIR, "tatoeba:99", "una frase", now=T0)
        sid = wordstore.make_set(*PAIR, "Animals", now=T0)["id"]
        for i, w in enumerate(("topo", "gatto")):
            wordstore.put_in_set(*PAIR, sid, w, now=T0 + timedelta(minutes=i))
        wordstore.put_in_set(*PAIR, sid, "gattaccio", meaning="ugly cat", own=True, now=T0 + timedelta(minutes=5))
        self.fix(FIX)
        self.fix(dict(FIX, key="topo", head="topo", trans="mouse", was="mouse", outcome="kept"))
        for doc in (OWN, TATOEBA, VIDEO):
            wordsentences.save(*PAIR, doc, now=T0)

    def fix(self, doc):
        p = os.path.join(wordstore.pair_dir(*PAIR), "meanings", wordstore.file_of("%s|%s" % (doc["key"], doc["trans"])))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(doc, fh)
        return p

    def export(self, **more):
        s = wordsexport.survey(*PAIR)
        choice = dict({g: [x["id"] for x in s[g]] for g in wordsexport.GROUPS}, said=True, **more)
        path, name, _notes = wordsexport.pack(*PAIR, choice, now=T0)
        with open(path, "rb") as fh:
            return fh.read(), name


def inside(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        return json.loads(z.read(wordsexport.WORDS)), json.loads(z.read(wordsexport.MANIFEST))


def door():
    out = {}
    for here, _d, names in os.walk(wordstore.WORDS_DIR):
        for n in names:
            with open(os.path.join(here, n), "rb") as fh:
                out[os.path.relpath(os.path.join(here, n), wordstore.WORDS_DIR)] = fh.read()
    return out


def fields(v, at=()):
    if isinstance(v, dict):
        for k, x in v.items():
            yield k
            yield from fields(x)
    elif isinstance(v, list):
        for x in v:
            yield from fields(x)


@test("words export: it holds what was made, and nothing of what was learned")
@on(Two)
def _(t, me):
    me.ann()
    raw, name = me.export()
    doc, man = inside(raw)
    t.eq({g: len(doc[g]) for g in doc}, {"sentences": 3, "sets": 1, "words": 3, "meanings": 1}, "three sentences, a set, three words added, and the one meaning corrected")
    t.eq([w["head"] for w in doc["sets"][0]["words"]], ["topo", "gatto", "gattaccio"], "the set in its order")
    ok = set(wordsexport.SENT_FIELDS + wordsexport.LINK_FIELDS + wordsexport.WORD_FIELDS + wordsexport.CREDIT_FIELDS + wordsexport.MEAN_FIELDS +
             wordsexport.GROUPS) | {"no", "by", "lang"}
    t.eq(sorted(set(fields(doc)) - ok), [], "no other field is in it")
    whole = json.dumps([doc, man], ensure_ascii=False)
    for what, rx in (("an hour", r"\d\d:\d\d"), ("a video's name", "Un video|abc123"), ("a setting", "new_per_day"), ("a flag", "tatoeba:99")):
        t.lacks(whole, re.compile(rx), "no " + what)
    ids = [x["id"] for g in ("sentences", "sets") for x in wordsexport.survey(*PAIR)[g]]
    t.ok(ids and not any(i in whole for i in ids), "no id of this computer")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        t.all(z.infolist(), lambda i: i.date_time[3:] == (0, 0, 0), "and the zip's own list has no hour")
    t.ok(re.fullmatch(r"parseh-words-it-en-\d{8}\.zip", name), "its name says the pair and the day", name)


@test("words export: words that came from a book say nothing of the book")
@on(Two)
def _(t, me):
    """The pack was built with a book and a video of ann's; her words, a set and a sentence come from them, and their files
    carry the book's name and id wherever a file of the door, this Parseh's or an older one's, could hold them."""
    TITLE, SLUG = "La coscienza di Prova", "coscienza-prova-77"
    line = "Lo zanzariere pende sopra il letto bianco."
    origin = {"source": "chunk", "kind": "book", "book": TITLE, "slug": SLUG, "chapter": "Il fumo", "href": "/books/it/%s/#c4" % SLUG, "link": "/books/it/%s/" % SLUG,
              "name": TITLE, "collection": TITLE}
    with contextlib.closing(sqlite3.connect(wordpack.path_for(*PAIR))) as c, c:
        cols = [r[1] for r in c.execute("PRAGMA table_info(sent)") if r[1] != "id"]
        for src in (line, OWN["src"]):
            c.execute("INSERT INTO sent (%s) SELECT %s FROM sent WHERE source = 3 LIMIT 1" % (", ".join(cols), ", ".join(
                {"src": "?1", "origin": "?2", "ref": "?3"}.get(x, x) for x in cols)), (src, json.dumps(origin), "chunk:%s:4.1:%d" % (SLUG, len(src))))
    wordstore._PACKS.clear()
    wordstore.add_confirm(*PAIR, "zanzariere", "mosquito net", sentence=line, now=T0, own=True)
    sid = wordstore.make_set(*PAIR, "Casa", now=T0)["id"]
    wordstore.put_in_set(*PAIR, sid, "zanzariere", now=T0)
    wordstore.put_in_set(*PAIR, sid, "lenzuolo", meaning="sheet", own=True, sentence=line, now=T0)
    me.study(T0, n=2)
    for doc in (OWN, VIDEO):
        wordsentences.save(*PAIR, doc, now=T0)
    me.fix(FIX)

    def planted(x):
        """A file of the door with the book named in every place one could be."""
        x.update(source=origin, origin=origin, credit=dict(origin, **(x.get("credit") or {})), book=TITLE, slug=SLUG)
        for k in ("added", "words"):
            for y in [x[k]] if isinstance(x.get(k), dict) else x.get(k) or ():
                y.update(source=origin, origin=origin, credit=dict(origin), book=TITLE)
        return x
    d, n = wordstore.pair_dir(*PAIR), 0
    for here, _d, names in os.walk(d):
        for name in names:
            p = os.path.join(here, name)
            with open(p, encoding="utf-8") as fh:
                x = json.load(fh)
            if isinstance(x, dict) and os.path.relpath(here, d).split(os.sep)[0] in ("sets", "sentences", "schedule", "meanings"):
                n += 1
                with open(p, "w", encoding="utf-8") as fh:
                    json.dump(planted(x), fh)
    wordstore._SCHED.clear()
    t.ok(n >= 7, "the book is named in the door's own files", n)
    doc, man = inside(me.export()[0])
    t.eq([len(doc[g]) for g in ("sentences", "sets", "meanings")], [2, 1, 1], "what came from the book goes out")
    t.has(json.dumps(doc), line, "with the sentence the word was met in, when that is ticked")
    whole = json.dumps([doc, man], ensure_ascii=False)
    for what, said in (("the book's title", TITLE), ("its id", SLUG), ("its chapter", "Il fumo"), ("an address of its page", "/books/"), ("the video's title", "Un video"), ("the video's id", "abc123")):
        t.ok(said not in whole, what + " is nowhere in the file", whole if said in whole else "")
    page = json.dumps(wordsexport.survey(*PAIR), ensure_ascii=False)
    t.ok(TITLE not in page and SLUG not in page, "nor on the page that makes it")


@test("words export: a collection's sentence goes with its credit, a video's with nobody's name")
@on(Two)
def _(t, me):
    me.ann()
    by = {x["src"]: x for x in inside(me.export()[0])[0]["sentences"]}
    c = by[TATOEBA["src"]]["credit"]
    t.eq(([x["no"] for x in c["tatoeba"]], c["licence"], c["of"]), ([1, 2, 3], "CC BY 2.0 FR", "both"), "Tatoeba's, with its numbers and licence")
    t.ok("credit" not in by[OWN["src"]] and "credit" not in by[VIDEO["src"]], "hers has none, and the video's line is not said to be one")


@test("words export: what is not ticked is not in it")
@on(Two)
def _(t, me):
    me.ann()
    s = wordsexport.survey(*PAIR)
    path, _n, _w = wordsexport.pack(*PAIR, {"words": [x["id"] for x in s["words"] if x["head"] == "zanzara"]}, now=T0)
    with open(path, "rb") as fh:
        doc = inside(fh.read())[0]
    t.eq(doc, {"sentences": [], "sets": [], "words": [{"key": "zanzara", "head": "zanzara", "meaning": "mosquito", "own": True}], "meanings": []},
         "one word, without the sentence it was added with")
    with me.look.raises(wordsbackup.BackupError, "Nothing is ticked"):
        wordsexport.pack(*PAIR, {}, now=T0)


@test("words export: taken in, what was not here is here, and is asked")
@on(Two)
def _(t, me):
    me.ann()
    raw, _n = me.export()
    me.at("bob", words_fixture.italian)
    got = wordsexport.read(raw)
    n = wordsexport.take_in(got, now=T0)
    t.eq((n["sentences"], n["sets"], n["look"], n["words_here"]), (3, 1, 0, 0), "three sentences and a set, none to look at, and nothing said to be here already")
    sets = {s["name"]: s for s in wordstore.sets(*PAIR, now=T0)}
    t.eq(sorted(sets), ["Animals", "Words from others"], "the words in no set have one of their own")
    t.eq([w["head"] for w in wordstore.set_words(*PAIR, sets["Animals"]["id"])["words"]], ["topo", "gatto", "gattaccio"], "the order is hers")
    t.eq(wordstore.next(*PAIR, {"added": True}, T0).get("state") == "ok", False, "and none of them fills the next session")
    asked, at = {}, T0
    for _i in range(12):
        r = wordstore.next(*PAIR, {"topic": "set:" + sets["Words from others"]["id"]}, at)
        if r["state"] != "ok":
            break
        asked.setdefault(r["unit"], r)
        wordstore.answer(*PAIR, r["unit"], {"form": r["post"]["form"], "result": "right", "ref": r["post"]["ref"],
                                            "trans": r["post"]["trans"]}, at, reps=r["post"]["reps"])
        at += timedelta(seconds=30)
    t.ok({"zanzara", "uva", "qui"} <= set(asked), "her words are studied from that set", sorted(asked))
    t.has(json.dumps(asked["uva"]["exercise"], ensure_ascii=False), "raisins (my own)", "a meaning she typed for a word of the pack is the one asked")
    says = asked["zanzara"]["exercise"]["origin"]["says"]
    t.ok(re.search("another person", says) and not re.search("typed by you|typed yourself", says), "and it is said to be another person's", says)


@test("words export: a sentence taken in says whose it is, and keeps its credit when it is edited")
@on(Two)
def _(t, me):
    me.ann()
    raw, _n = me.export()
    me.at("bob", words_fixture.italian)
    wordsexport.take_in(wordsexport.read(raw), now=T0)
    rows = {x["src"]: x for x in wordsentences.sentences(*PAIR)["sentences"]}
    x = rows[TATOEBA["src"]]
    t.all(rows.values(), lambda r: r.get("taken"), "each is marked as taken in")
    t.has(x["credit_said"], re.compile(r"Tatoeba.*#1.*CC BY 2\.0 FR"), "the list says the credit")
    t.eq(rows[OWN["src"]]["credit_said"], "", "hers has none to say")
    cand = [c for c in wordsentences.candidates(*PAIR, "cane") if c["src"] == TATOEBA["src"]][0]
    o = wordgen.origin_of(cand)
    t.has(o["says"], "another person", "under an exercise it is not said to be one's own")
    t.ok(o.get("licence") == "CC BY 2.0 FR" and "tatoeba.org/sentences/show/1" in wordspage.origin_html(o), "and its credit and licence are there", o)
    wordsentences.save(*PAIR, dict(TATOEBA, dst="My brother has a little dog.", words=[dict(TATOEBA["words"][0], ties=[[24, 3]])]), sid=x["id"], now=T0)
    y = wordsentences.get(*PAIR, x["id"])
    t.has(y["credit_said"], "the translation is their own", "its translation changed, the credit is the sentence's alone")
    wordsentences.save(*PAIR, dict(OWN), sid=x["id"], now=T0)
    t.ok(not wordsentences.get(*PAIR, x["id"]).get("credit_said"), "another sentence written in its place has no such credit")
    # and out again, to a third person
    again = {s["src"]: s for s in inside(me.export()[0])[0]["sentences"]}
    t.ok("credit" not in again[OWN["src"]], "nor does it go on with it")


@test("words export: nothing here is overwritten, and a second time nothing is added")
@on(Two)
def _(t, me):
    me.ann()
    raw, _n = me.export()
    me.at("bob", words_fixture.italian)
    mine = wordstore.make_set(*PAIR, "animals", now=T0)["id"]
    wordstore.put_in_set(*PAIR, mine, "gatto", now=T0)
    wordstore.add_confirm(*PAIR, "zanzara", "gnat", now=T0, own=True)
    wordsentences.save(*PAIR, dict(OWN), now=T0)
    was = door()
    got = wordsexport.read(raw)
    plan = wordsexport.plan(got, now=T0)
    n = wordsexport.take_in(got, now=T0)
    t.eq(plan["add"], n, "what was said before is what was done")
    now = door()
    t.eq({k: now.get(k) for k in was}, was, "every file that was here is as it was")
    t.ok(n["sentences_here"] == 1 and n["sets_here"] == 1 and n["words_here"] >= 2, "what was here is counted", n)
    t.eq([m["key"] for m in wordstore.set_words(*PAIR, mine)["words"]], ["gatto", "topo", "gattaccio"], "a set of the same name has the words it lacked")
    t.ok(wordsexport.plan(got, now=T0)["nothing"], "the file has nothing more to give")
    wordsexport.take_in(got, now=T0 + timedelta(days=1))
    t.eq(door(), now, "and taken in again it changes nothing")


@test("words export: a corrected meaning goes, and never over what was judged there")
@on(Two)
def _(t, me):
    me.ann()
    raw, _n = me.export()
    t.eq(inside(raw)[0]["meanings"], [{k: FIX[k] for k in wordsexport.MEAN_FIELDS}], "the correction, with no day and no level")
    for what, had in (("nothing judged", None), ("taken back there", dict(FIX, outcome="back")), ("corrected otherwise", dict(FIX, now="cur"))):
        me.at("bob " + what, words_fixture.italian)
        p = me.fix(had or FIX)
        if had is None:
            os.unlink(p)
        n = wordsexport.take_in(wordsexport.read(raw), now=T0)
        with open(p, encoding="utf-8") as fh:
            got = json.load(fh)
        t.eq(((n["meanings"], n["meanings_here"]), got["now"] if had is None else got), ((0, 1), had) if had else ((1, 0), "hound"), what)
        if had is None:
            t.eq((got["outcome"], got["by"], got["taken"]), ("changed", "assistant", True), "kept as such a correction is, and as taken in")
    with me.look.raises(wordsbackup.BackupError, "not what Parseh writes"):
        doc, man = inside(raw)
        doc["meanings"][0]["now"] = ""
        data = json.dumps(doc).encode()
        man["files"][wordsexport.WORDS] = {"sha256": wordsbackup._sha(data), "size": len(data)}
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as z:
            z.writestr(wordsexport.MANIFEST, json.dumps(man))
            z.writestr(wordsexport.WORDS, data)
        wordsexport.read(out.getvalue())


@test("words export: a word that comes in a set and by itself is not said to be here already")
@on(Two)
def _(t, me):
    sid = wordstore.make_set(*PAIR, "Insects", now=T0)["id"]
    wordstore.add_confirm(*PAIR, "zanzara", "mosquito", now=T0, own=True)
    wordstore.put_in_set(*PAIR, sid, "zanzara", meaning="mosquito", own=True, now=T0)
    raw, _n = me.export()
    doc = inside(raw)[0]
    t.eq(([w["key"] for w in doc["sets"][0]["words"]], [w["key"] for w in doc["words"]]), (["zanzara"], ["zanzara"]), "the file says it twice")
    me.at("bob", words_fixture.italian)
    n = wordsexport.take_in(wordsexport.read(raw), now=T0)
    t.eq((n["words"], n["words_here"], n["from_others"]), (1, 0, 0), "one word comes in, and it stands in its set only")


@test("words export: two computers of one person that take in one file have the same things")
@on(Two)
def _(t, me):
    me.ann()
    raw, _n = me.export()
    got = []
    for name in ("bob", "bob's phone"):
        me.at(name, words_fixture.italian)
        wordsexport.take_in(wordsexport.read(raw), now=T0)
        got.append(door())
    t.eq(got[0], got[1], "the same files by the same names, so the sync has nothing to double")


@test("words export: a pack without the meaning, and no pack at all")
@on(Two)
def _(t, me):
    me.ann()
    raw, _n = me.export()
    me.at("bob", words_fixture.italian)
    me.rebuild(lambda c: (c.execute("DELETE FROM trans WHERE key = 'cane'"), c.execute("DELETE FROM word WHERE key = 'topo'"),
                          c.execute("UPDATE word SET gloss = 'hound' WHERE key = 'cane'")))
    wordstore._PACKS.clear()
    n = wordsexport.take_in(wordsexport.read(raw), now=T0)
    t.eq(n["look"], 3, "its sentences need a look")
    t.eq(wordsentences.count(*PAIR)["look"], 3, "and the list says the same")
    t.eq(n["bare"], 1, "a set's word with no meaning that this pack has not is said")
    me.at("carla")
    got = wordsexport.read(raw)
    t.eq((wordsexport.plan(got, now=T0)["pack"], wordsexport.take_in(got, now=T0)["sentences"]), (False, 3), "no pack is needed to take it in")


@test("words export: a file that is not one is refused, and nothing is touched")
@on(Two)
def _(t, me):
    me.ann()
    raw, _n = me.export()

    def made(edit, man_edit=None):
        doc, man = inside(raw)
        edit(doc)
        data = json.dumps(doc).encode()
        man["files"][wordsexport.WORDS] = {"sha256": wordsbackup._sha(data), "size": len(data)}
        if man_edit:
            man_edit(man)
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as z:
            z.writestr(wordsexport.MANIFEST, json.dumps(man))
            z.writestr(wordsexport.WORDS, data)
        return out.getvalue()
    same = lambda d: None
    me.at("bob", words_fixture.italian)
    was = door()
    for what, bad, says in (
            ("a word outside its sentence", made(lambda d: d["sentences"][0]["words"][0].update(at=500)), "not what Parseh writes"),
            ("a number for a text", made(lambda d: d["words"][0].update(meaning=3)), "not what Parseh writes"),
            ("a word that is a path", made(lambda d: d["words"][0].update(key="../../x")), "not what Parseh writes"),
            ("a newer one", made(same, lambda m: m.update(format="parseh-words-export/2")), "newer Parseh"),
            ("another language", made(same, lambda m: m.update(pair={"code": "xx", "gloss": "en", "name": "Xish", "gloss_name": "English"})), "Xish"),
            ("a backup", wordsbackup_of(me), "is not an export")):
        with me.look.raises(wordsbackup.BackupError, says, what):
            wordsexport.read(bad)
    me.look.eq(door(), was)
    doc = made(lambda d: d["sentences"][0].update(credit={"name": "x", "link": "javascript:alert(1)"}))
    me.look.eq(wordsexport.read(doc).doc["sentences"][0]["credit"], {"name": "x"}, "a link that is not the web's")


def wordsbackup_of(me):
    me.study(T0, n=1)
    path, _n, _w = wordsbackup.pack(T0)
    with open(path, "rb") as fh:
        raw = fh.read()
    import shutil
    shutil.rmtree(wordstore.WORDS_DIR)
    wordstore._SCHED.clear()
    return raw


@test("words export: nothing of a dictionary that allows no altered version goes out")
@on(Two)
def _(t, me):
    import texts
    from unittest import mock
    texts_at = os.path.join(me.tmp, "texts")
    me.put(mock.patch.object(texts, "STORE", texts_at))
    src = "zh.moe"
    t.ok(owndict.whole_only(src) and not owndict.whole_only("fa.wiktionary"), "the source's own record says it (derive: false)")
    zh = ("zh", "en")
    me.at("ann")
    texts.keep_sentence("zh", "en", "他是老師。", {"chunks": [{"t": "他是老師。", "en": "He is a teacher."}], "translation": "He is a teacher."}, "dictionary:zh.moe:12")
    for s, d in (("他是老師。", "He is a teacher."), ("我是學生。", "I am a student.")):
        wordsentences.save(*zh, {"src": s, "dst": d, "words": [{"at": 1, "len": 1, "meaning": "is"}]}, now=T0)
    entry = {"source": src, "id": src + ":7", "senses": [{"text": "教導學生的人。"}]}
    me.put(mock.patch.object(owndict, "entries", lambda code, word, **k: [entry] if k.get("quoted") and word == "老師" else []))
    wordstore.add_confirm(*zh, "老師", "教導學生的人", now=T0, own=True)
    wordstore.add_confirm(*zh, "學生", "student", now=T0, own=True)
    for w, now in (("老師", "教導學生"), ("學生", "pupil")):
        d = os.path.join(wordstore.pair_dir(*zh), "meanings")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, wordstore.file_of(w + "|x")), "w", encoding="utf-8") as fh:
            json.dump({"key": w, "trans": "x", "head": w, "was": "x", "now": now, "outcome": "changed"}, fh)
    got, notes = wordsexport._gather(*zh)
    t.eq([x["src"] for x in got["sentences"].values()], ["我是學生。"], "a sentence Parseh translated from one of its entries stays; one's own goes")
    t.ok("學生" in got["words"] and "老師" not in got["words"], "a piece of its entry given as a meaning stays", sorted(got["words"]))
    t.eq([x["now"] for x in got["meanings"].values()], ["pupil"], "and so does a correction made of it")
    t.has(" ".join(notes), re.compile("3 things were left out.*licence"), "and it is said that they were left out")
    t.ok(wordsexport.names_barred({"meaning": "x", "from": ["zh.moe:3"]}), "whatever names it, in any field")
