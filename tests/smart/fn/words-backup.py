# SPDX-License-Identifier: GPL-3.0-or-later
"""THE WORDS DOOR'S BACKUP (a0.8.11; lib/wordsbackup.py, lib/storeswap.py, docs/words-files.md): made on one computer, put in on
another in its two ways, cut in the middle, damaged, newer; and its part, and Texts', of the backup of everything.  Two installs are
two folders, each with a pack of its own or none."""
import io
import json
import os
import re
import zipfile
from datetime import timedelta
from unittest import mock

from fn import test
import scene
import storeswap
import syncrules
import syncunits
import wordsbackup
import wordskeep
import wordsentences
import words_fixture
import wordpack
import wordstore

W = scene.LOADED["words-rules"]
Case, on, T0 = W.Case, W.on, W.T0
PAIR = ("it", "en")
DOC = {"src": "Il cane dorme qui.", "dst": "The dog sleeps here.", "words": [
    {"at": 3, "len": 4, "key": "cane", "meaning": "dog", "ties": [[4, 3]]},
    {"at": 14, "len": 3, "meaning": "here", "ties": [[15, 4]]}]}


class Two(W.Store):
    """Two computers: self.at("one"), self.at("two").  The first has the Italian pack."""
    def setUp(self):
        super().setUp()
        self.at("one")

    def at(self, name):
        for mod, attr, sub in ((wordstore, "WORDS_DIR", "words"), (wordpack, "CORPUS_DIR", "corpus")):
            setattr(mod, attr, os.path.join(self.tmp, name, sub))
        wordstore._SCHED.clear()
        wordstore._PACKS.clear()
        if name == "one" and not os.path.exists(wordpack.path_for(*PAIR)):
            words_fixture.italian(wordpack.path_for(*PAIR)).close()

    def learn(self, n=3, now=T0):
        return [r["unit"] for r, _a in self.study(now, n=n)]

    def backup(self, now=T0):
        path, _name, _notes = wordsbackup.pack(now)
        with open(path, "rb") as fh:
            return fh.read()

    def all_of_it(self):
        """Everything a person can have in the door."""
        units = self.learn(4)
        wordstore.forget(*PAIR, units[0], now=T0)
        wordstore.study_again(*PAIR, units[1], now=T0 + timedelta(days=1))
        wordstore.keep_on_form1(*PAIR, units[2], True, now=T0)
        wordstore.block(*PAIR, "tatoeba:1", "a sentence", now=T0)
        wordstore.set_settings(*PAIR, {"new_per_day": 7})
        sid = wordstore.make_set(*PAIR, "Animals", now=T0)["id"]
        wordstore.put_in_set(*PAIR, sid, "gatto", now=T0)
        wordstore.put_in_set(*PAIR, sid, "gattaccio", meaning="ugly cat", own=True, now=T0)
        wordsentences.save(*PAIR, DOC, now=T0)
        return units


def files(d=None):
    """{rel: bytes} of the store, what a kill leaves beside it included; a pair's lock (lib/onewriter.py: .it-en.lock,
    empty, no one's data) is not of it."""
    out = {}
    top = d or wordstore.WORDS_DIR
    for here, _dirs, names in os.walk(top):
        for n in names:
            if here == top and re.fullmatch(r"\.[\w-]+\.lock", n):
                continue
            with open(os.path.join(here, n), "rb") as fh:
                out[os.path.relpath(os.path.join(here, n), top)] = fh.read()
    return out


def door(d=None):
    return {k: v for k, v in files(d).items() if not k.startswith("saved")}


def rewritten(raw, edit):
    """A backup with its list changed by hand."""
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw)) as z, zipfile.ZipFile(out, "w") as w:
        parts = {n: z.read(n) for n in z.namelist()}
        man = json.loads(parts[wordsbackup.MANIFEST])
        edit(man, parts)
        parts[wordsbackup.MANIFEST] = json.dumps(man).encode()
        for n, b in parts.items():
            w.writestr(n, b)
    return out.getvalue()


@test("words backup: every kind of the door's that the sync knows is in the backup")
def _(t):
    kinds = {k for k in syncunits.KINDS if k.startswith("word")}
    held = {k for row in wordsbackup.STORES for k in row[3]}
    t.eq(kinds - held, set(), "a store added to the door is added to its backup")


@test("words backup: a whole door is the same on another computer, and learning goes on where it was")
@on(Two)
def _(t, me):
    me.all_of_it()
    was, raw = door(), me.backup()

    def session():
        """The next ten of a later day, each answered right: the word, how it is asked, how often it was."""
        at = T0 + timedelta(days=2)
        return [(x["unit"], x["post"]["form"], x["post"]["reps"]) for x, _a in me.study(at, n=10)]
    there = session()
    t.ok(any(r for _u, _f, r in there), "the session there has words answered before", there)
    t.ok(any("undo" in k for k in was) and any("sentences" in k for k in was), "there is a forgotten word and a sentence")
    me.at("two")
    got = wordsbackup.read(raw)
    plan = wordsbackup.plan(got, now=T0)["pairs"][0]
    t.eq((plan["sets"], plan["sentences"], plan["forgotten"], plan["pack"], plan["pack_here"]), (1, 1, 1, True, False),
         "what it holds is said, and that the pack is not here")
    wordsbackup.put_back(got, now=T0)
    t.eq(door(), was, "put back where there was nothing, without a pack: every file is the same")
    words_fixture.italian(wordpack.path_for(*PAIR)).close()
    wordstore._PACKS.clear()
    t.eq(session(), there, "and the same session follows, word for word")


@test("words backup: add what is missing leaves what was done here")
@on(Two)
def _(t, me):
    units = me.all_of_it()
    raw = me.backup()
    me.at("two")
    words_fixture.italian(wordpack.path_for(*PAIR)).close()
    wordstore.set_settings(*PAIR, {"new_per_day": 3})
    mine = wordstore.make_set(*PAIR, "animals", now=T0)["id"]
    wordstore.add_confirm(*PAIR, units[1], "", now=T0)
    here = wordstore.next(*PAIR, {}, T0 + timedelta(days=3))
    wordstore.answer(*PAIR, here["unit"], {"form": here["post"]["form"], "result": "wrong", "ref": here["post"]["ref"],
                                           "trans": here["post"]["trans"]}, T0 + timedelta(days=3), reps=here["post"]["reps"])
    was = door()
    got = wordsbackup.read(raw)
    n = wordsbackup.add(got, now=T0)["pairs"]["it-en"]
    now = door()
    t.eq({k: now.get(k) for k in was if "schedule" in k}, {k: v for k, v in was.items() if "schedule" in k},
         "the word answered here keeps its answers")
    t.eq(wordstore.settings(*PAIR)["new_per_day"], 3, "and the settings chosen here stay")
    t.eq([(s["name"], s["id"]) for s in wordstore.sets(*PAIR, now=T0)], [("animals", mine)], "a set of the same name is one set")
    t.eq({m["key"] for m in wordstore.set_words(*PAIR, mine)["words"]}, {"gatto", "gattaccio"}, "with the backup's words in it")
    t.ok(n["words"] and n["words_kept"] == 1 and n["sentences"] == 1, "what came in and what stayed is counted", n)
    t.ok(wordsbackup.plan(got, now=T0)["nothing"], "the same file has nothing more to add")
    again = door()
    wordsbackup.add(got, now=T0)
    t.eq(door(), again, "and added twice it changes nothing")


@test("words backup: put back makes the door the backup's, and what was here is saved first")
@on(Two)
def _(t, me):
    me.learn(2)
    was, raw = door(), me.backup()
    wordstore.set_settings("fa", "en", {"new_per_day": 1})
    me.learn(2, T0 + timedelta(days=1))
    wordsentences.save(*PAIR, DOC, now=T0)
    later = door()
    p = wordsbackup.plan(wordsbackup.read(raw), now=T0)
    t.ok(p["pairs"][0]["lose"] >= 1 and p["only_here"] == ["fa-en"], "what would go is said before", p)
    name = wordsbackup.put_back(wordsbackup.read(raw), now=T0 + timedelta(days=1))["saved"]
    t.eq(door(), was, "the door is as it was, a pair begun since gone")
    t.eq([s["name"] for s in wordsbackup.saved()], [name], "the copy is in the list")
    wordsbackup.put_back(wordsbackup.read(wordsbackup.saved_path(name)), now=T0 + timedelta(days=2))
    t.eq(door(), later, "and the copy brings back what was here")


@test("words backup: cut anywhere, what was there is there after the next start")
@on(Two)
def _(t, me):
    me.all_of_it()
    raw = me.backup()
    me.at("two")
    words_fixture.italian(wordpack.path_for(*PAIR)).close()
    me.learn(2)
    was = door()
    got = wordsbackup.read(raw)

    class Killed(BaseException):
        pass
    real, undo, n, whole = (os.replace, os.unlink), storeswap._undo, 0, []
    while True:
        left = [n]

        def cut(fn):
            def go(*a, **k):
                if left[0] == 0:
                    raise Killed()
                left[0] -= 1
                return fn(*a, **k)
            return go
        storeswap._undo = lambda *_a: storeswap.Undone()    # a process killed does not clean up
        os.replace, os.unlink = cut(real[0]), cut(real[1])
        try:
            wordsbackup.put_back(got, now=T0 + timedelta(days=1))
            done = True
        except Killed:
            done = False
        finally:
            (os.replace, os.unlink), storeswap._undo = real, undo
        if done:
            break
        wordsbackup.recover()
        whole.append(door())
        n += 1
    done = door()
    t.ok(len(whole) > 15, "it has many steps to be cut at", len(whole))
    t.ok(done != was, "not cut, it is done")
    t.all(whole, lambda x: x in (was, done), "cut at any of them, it is all undone or all done")
    t.all(whole[:-2], lambda x: x == was, "and undone until its last")
    t.lacks(" ".join(files()), ".swap-", "and nothing is left beside it")


@test("words backup: a file damaged, newer or of another kind is refused in words, and nothing is touched")
@on(Two)
def _(t, me):
    me.all_of_it()
    raw = me.backup()
    me.at("two")
    one = [n for n in zipfile.ZipFile(io.BytesIO(raw)).namelist() if "schedule" in n][0]

    def spoil(man, parts):
        parts[one] = parts[one].replace(b"state", b"stale", 1)

    def outside(man, parts):
        parts["words/it-en/../../x.json"] = parts[one]
        man["files"]["words/it-en/../../x.json"] = man["files"][one]
    for what, bad, says in (
            ("a changed file", rewritten(raw, spoil), r"damaged"),
            ("a file missing", rewritten(raw, lambda m, p: p.pop(one)), r"damaged"),
            ("half of it", raw[:len(raw) // 2], r"not a zip"),
            ("a newer one", rewritten(raw, lambda m, p: m.update(format="parseh-words-backup/2")), r"newer Parseh"),
            ("another zip", rewritten(raw, lambda m, p: m.update(format="parseh-everything/1")), r"is not a backup of your Words"),
            ("a place outside", rewritten(raw, outside), r"not something a backup of your Words holds")):
        with me.look.raises(wordsbackup.BackupError, says, what):
            wordsbackup.read(bad)
    me.look.eq(files(), {})


@test("words backup: a learner's own copy of a file that cannot be read is left out and said")
@on(Two)
def _(t, me):
    me.learn(2)
    bad = os.path.join(me.sdir(), me.files()[0])
    with open(bad, "w") as fh:
        fh.write("{")
    path, _name, notes = wordsbackup.pack(T0)
    t.has(" ".join(notes), os.path.basename(bad), "the file is named")
    with open(path, "rb") as fh:
        t.eq(len(wordsbackup.read(fh.read()).pairs["it-en"]), len(door()) - 1, "the rest is in it")


TEXT = {"text": "Il cane dorme.", "title": "A dog", "code": "it", "variety": None, "gloss": "en"}


@test("words backup: the backup of everything holds Words and Texts, and an older Parseh still reads the rest")
def _(t):
    import texts
    d = t.door()
    wordstore.set_settings("it", "en", {"new_per_day": 4})
    tid = texts.new_text(TEXT["text"], "it", "en", title="A dog")["id"]
    r = d.get("/settings/api/backups/everything")
    with zipfile.ZipFile(io.BytesIO(r.body)) as z:
        man = json.loads(z.read("parseh-everything.json"))
    t.eq(sorted(man["more"]), ["texts.zip", "words.zip"], "both are in it")
    t.ok(not {"texts.zip", "words.zip"} & set(man["files"]), "where an older Parseh does not refuse them")
    days = d.get("/settings/api/backups/state").json
    t.has(json.dumps(days), '"words"', "the day is written for the words too")
    before = door()
    import shutil
    shutil.rmtree(wordstore.WORDS_DIR)
    shutil.rmtree(texts.STORE)
    got = d.ask("POST", "/settings/api/backups/everything/load", r.body, {"Content-Type": "application/zip"})
    t.eq(got.status, 201, "it is loaded: %s" % got.text[:300])
    got = got.json
    t.eq(door(), before, "loaded, the words are back")
    t.eq([x["id"] for x in texts.list_texts()], [tid], "and the text")
    t.ok({"words", "texts"} <= {p["part"] for p in got["parts"]}, "each is a part of the report", got)


@test("words backup: a sentence made from a dictionary that allows no altered version is not in the backup of Texts")
def _(t):
    import textsbackup
    import texts
    t.door()
    import owndict
    barred = [k for k in ("zh.moe",) if owndict.whole_only(k)]
    t.eq(barred, ["zh.moe"], "the source says so itself (derive: false)")
    rec = lambda: {"chunks": [{"t": "x", "en": "y"}], "translation": "y"}
    for s, src in (("一個例子", "dictionary:zh.moe:12"), ("兩個例子", "dictionary:bilingual:3")):
        texts.keep_sentence("zh", "en", s, rec(), src)
    path, _n, notes = textsbackup.pack()
    with zipfile.ZipFile(path) as z:
        inside = b"".join(z.read(n) for n in z.namelist() if n.count("/") == 3 and "sources" not in n).decode()
    t.has(inside, "兩個例子", "another dictionary's is in it")
    t.lacks(inside, "一個例子", "the barred one is not")
    t.has(" ".join(notes), re.compile("licence"), "and that is said")


@test("words backup: a corrected meaning is in it, and one taken back here stays taken back")
@on(Two)
def _(t, me):
    def put(**more):
        doc = dict({"key": "cane", "trans": "dog", "head": "cane", "was": "dog", "now": "hound", "outcome": "changed"}, **more)
        p = os.path.join(wordstore.pair_dir(*PAIR), "meanings", wordstore.file_of("cane|dog"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(doc, fh)
        return p
    put()
    path, _name, _notes = wordsbackup.pack(T0)
    got = wordsbackup.read(path)
    me.at("two")
    t.eq(wordsbackup.plan(got, now=T0)["pairs"][0]["add"]["meanings"], 1, "one corrected meaning is missing")
    p = put(outcome="back")
    t.eq(wordsbackup.plan(got, now=T0)["pairs"][0]["add"]["meanings"], 0, "taken back here, it is not")
    wordsbackup.put_back(got, now=T0)
    with open(p, encoding="utf-8") as fh:
        t.eq(json.load(fh)["outcome"], "changed", "put back as it was, it is the backup's")


@test("words backup: every write or none, and what was written is told to the sync")
@on(Two)
def _(t, me):
    root = os.path.join(me.tmp, "store")
    os.makedirs(os.path.join(root, "it-en", "sets", "ab"))
    for rel in ("it-en/one.json", "it-en/sets/ab/two.json"):
        with open(os.path.join(root, rel), "w") as fh:
            fh.write("before")

    def holds():
        return {os.path.relpath(os.path.join(d, n), root): open(os.path.join(d, n)).read() for d, _s, ns in os.walk(root) for n in ns if not n.endswith(".lock")}
    was, real = holds(), os.replace

    def full(a, b):
        if b.endswith("three.json"):
            raise OSError("no space left")
        return real(a, b)
    new = {"it-en/one.json": b"after", "it-en/three.json": b"after"}
    with mock.patch("os.replace", full), me.look.raises(OSError, "no space left"):
        storeswap.apply(root, new, ["it-en/sets/ab/two.json"])
    t.eq(holds(), was, "an error on the way: what was there is there at once, with no start of Parseh's between")
    t.eq(sorted(os.listdir(root)), [".swap.lock", "it-en"], "and nothing of the work is left")
    told = []
    with mock.patch.object(storeswap.synctouch, "touch", told.append):
        storeswap.apply(root, new, ["it-en/sets/ab/two.json"])
    t.eq(sorted(os.path.relpath(x, root) for x in told), ["it-en/one.json", "it-en/sets/ab/two.json", "it-en/three.json"], "each file written or removed is told to the sync")
    t.eq(sorted(os.listdir(os.path.join(root, "it-en"))), ["one.json", "three.json"], "and the folders emptied are gone")


@test("words backup: a paired computer takes a backup put back, and never undoes it")
def _(t):
    s = t.stand()
    desk = s.partner("Desk")

    def study(_s, words, at):
        wordstore._SCHED.clear()
        for w in words:
            wordstore.add_confirm(*PAIR, w, "meaning of " + w, now=at, own=True)
            wordstore.answer(*PAIR, w, {"form": 2, "result": "right"}, at)

    def has(_s):
        """A word -> how many answers it has."""
        d, out = os.path.join(wordstore.pair_dir(*PAIR), "schedule"), {}
        for n in sorted(os.listdir(d)) if os.path.isdir(d) else ():
            with open(os.path.join(d, n), encoding="utf-8") as fh:
                doc = json.load(fh)
            out[doc["head"]] = len(doc["history"])
        return out
    with_pack = lambda _s: words_fixture.italian(wordpack.path_for(*PAIR)).close()      # noqa: E731
    with_pack(s)
    desk.do(with_pack)
    now = wordstore._clock(None)
    study(s, ["alfa", "beta"], now)
    path, _name, _notes = wordsbackup.pack()
    with open(path, "rb") as fh:
        raw = fh.read()
    t.clock.move(3600)
    later = wordstore._clock(None)
    study(s, ["gamma"], later)
    wordstore.answer(*PAIR, "alfa", {"form": 2, "result": "wrong"}, later)
    s.sync()
    t.eq(desk.do(has), {"alfa": 2, "beta": 1, "gamma": 1}, "synced: the other computer has the three words")
    t.clock.move(60)
    wordsbackup.put_back(wordsbackup.read(raw))
    t.eq(has(s), {"alfa": 1, "beta": 1}, "put back: a later answer is gone, and a later word")
    s.sync()
    t.eq((has(s), desk.do(has)), ({"alfa": 1, "beta": 1},) * 2, "the other computer follows, and brings nothing back")
    desk.sync()
    t.eq((has(s), desk.do(has)), ({"alfa": 1, "beta": 1},) * 2, "asked from the other side too")
    # a word answered there and not synced yet keeps that answer
    t.clock.move(60)
    desk.do(lambda _s: bool(wordstore.answer(*PAIR, "beta", {"form": 2, "result": "right"}, wordstore._clock(None))))
    t.clock.move(60)
    desk.do(lambda _s: bool(wordstore.add_confirm(*PAIR, "delta", "meaning of delta", own=True)) and
            bool(wordstore.answer(*PAIR, "delta", {"form": 2, "result": "right"})))
    row = lambda: wordskeep.newer()["partners"]      # noqa: E731
    t.eq(row(), [{"name": "Desk", "asked": True, "words": 2}], "before one is put back, the other computer is asked: a word answered there since, and one that is not known here")
    with mock.patch.dict(syncrules.OPS, {"rules.when": None}), mock.patch.object(syncrules, "_call", lambda *a, **k: None):
        t.eq(row(), [{"name": "Desk", "asked": False, "words": 0}], "one that does not answer is said to be silent, never to have nothing")
    plan = wordsbackup.plan(wordsbackup.read(wordsbackup.saved_path(wordsbackup.saved()[0]["name"])))["pairs"][0]
    t.eq([plan[k] for k in ("studied", "lose", "older")] + [plan["here"]["studied"]], [3, 0, 0, 2], "the numbers of a copy with more: nothing lost")
    saved = wordsbackup.saved()[0]["name"]
    wordsbackup.put_back(wordsbackup.read(wordsbackup.saved_path(saved)))
    plan = wordsbackup.plan(wordsbackup.read(raw))["pairs"][0]
    t.eq([plan[k] for k in ("studied", "lose", "older")] + [plan["here"]["studied"]], [2, 1, 1, 3], "and of an older one: one word goes, one returns to its earlier day")
    s.sync()
    t.eq((has(s), desk.do(has)), ({"alfa": 2, "beta": 2, "gamma": 1, "delta": 1},) * 2, "the copy of before put back: its words on both, and the answer and the word learned there since")
    t.eq(row(), [{"name": "Desk", "asked": True, "words": 0}], "then nothing newer is there")
