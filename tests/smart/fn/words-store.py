# SPDX-License-Identifier: GPL-3.0-or-later
"""THE WORDS DOOR'S STORE (lib/wordstore.py): the schedules, the settings, the queue, a word added by hand.
Every test has its own pack, made by hand (words_fixture.py), and says the time itself: the store may not read the clock."""
from datetime import datetime, timedelta, timezone
from fn import test
import json
import os
import scene
import shutil
import sqlite3
import srs
import sys
from unittest import mock
import wordpack
import words_fixture as F
import wordstore

W = scene.LOADED["words-rules"]
Case, on = W.Case, W.on

TZ = timezone(timedelta(hours=1))
T0 = datetime(2026, 12, 3, 10, 0, tzinfo=TZ)


def no_clock():
    raise AssertionError("the store read the clock")


class Base(Case):
    pair = ("it", "en")

    builder = staticmethod(F.italian)

    def setUp(self):
        for mod, name, value in ((wordpack, "CORPUS_DIR", os.path.join(self.tmp, "corpus")),
                                 (wordstore, "WORDS_DIR", os.path.join(self.tmp, "words")),
                                 (wordstore, "_wall", no_clock)):
            old = getattr(mod, name)
            setattr(mod, name, value)
            self.after(setattr, mod, name, old)
        wordstore._SCHED.clear()
        wordstore._PACKS.clear()
        if self.builder:
            self.builder(wordpack.path_for(*self.pair)).close()

    def rebuild(self, edit):
        """Change the pack as a rebuild would (a new file: new mtime and size)."""
        path = wordpack.path_for(*self.pair)
        c = sqlite3.connect(path)
        edit(c)
        c.commit()
        c.close()
        st = os.stat(path)
        os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + 10 ** 9))

    def sdir(self):
        return os.path.join(wordstore.pair_dir(*self.pair), "schedule")

    def files(self):
        try:
            return sorted(os.listdir(self.sdir()))
        except OSError:
            return []

    def sched(self, key):
        with open(os.path.join(self.sdir(), wordstore.file_of(key)), encoding="utf-8") as fh:
            return json.load(fh)

    def study(self, now, result="right", n=1, flt=None, **extra):
        out = []
        for _ in range(n):
            r = wordstore.next(*self.pair, flt or {}, now)
            if r["state"] != "ok":
                break
            outcome = {"form": r["post"]["form"], "result": result, "ref": r["post"]["ref"],
                       "trans": r["post"]["trans"], **extra}
            a = wordstore.answer(*self.pair, r["unit"], outcome, now, reps=r["post"]["reps"])
            out.append((r, a))
            now += timedelta(seconds=5)
        return out


class Keys(Case):
    pass


@test("store: file names are stable and reversible")
@on(Keys)
def _(t, me):
    me.look.eq(wordstore.file_of("cane"), "cane.json")
    me.look.eq(wordstore.file_of("cane|dog"), "cane%7Cdog.json")
    me.look.eq(wordstore.file_of("give up"), "give%20up.json")
    me.look.eq(wordstore.file_of("سگ"), "%D8%B3%DA%AF.json")
    me.look.eq(wordstore.file_of("ılık"), "%C4%B1l%C4%B1k.json")
    me.look.eq(wordstore.file_of("100%"), "100%25.json")
    for key in ("cane", "cane|dog", "犬", "می‌کنم", "ılık|warm", "a.b", "../x"):
        name = wordstore.file_of(key)
        me.look.lacks("/", name)
        me.look.eq(wordstore.key_of(name), key)
    me.look.eq(wordstore.key_of(".cane.json.1234.tmp"), None)


@test("store: pair folder is named as its pack")
@on(Keys)
def _(t, me):
    me.look.eq(wordstore.pair_name("it", "en"), "it-en")
    me.look.eq(os.path.basename(wordpack.path_for("it", "en")), "it-en.words.db")


class Settings(Base):
    pass


@test("store: only the settings changed are kept, and each is checked")
@on(Settings)
def _(t, me):
    s = wordstore.settings(*me.pair)
    me.look.eq((s["new_per_day"], s["reviews_per_day"], s["build_sentence"], s["typed"]), (20, 200, False, True))
    wordstore.set_settings(*me.pair, {"new_per_day": 5, "cards": "flip"})
    with open(os.path.join(wordstore.pair_dir(*me.pair), "pair.json")) as fh:
        me.look.eq(json.load(fh)["settings"], {"new_per_day": 5, "cards": "flip"})
    for bad in ({"new_per_day": -1}, {"new_per_day": "5"}, {"typed": 1}, {"cards": "both"},
                {"lowest_source": 7}, {"lowest_source": 0}, {"colour": "red"}, {"direction": "sideways"}):
        with me.look.raises(wordstore.WordsError, msg=bad):
            wordstore.set_settings(*me.pair, bad)
    s = wordstore.set_settings(*me.pair, {"new_per_day": None})
    me.look.eq((s["new_per_day"], s["cards"], s["explicit"]), (20, "flip", ["cards"]))


@test("store: the lowest source has six and a stored five was everything")
@on(Settings)
def _(t, me):
    # a0.8.0 improvements: sentences with no translation are source 5, the word alone moved to 6
    t.eq(wordstore.settings(*me.pair)["lowest_source"], 6, "the default is everything")
    path = os.path.join(wordstore.pair_dir(*me.pair), "pair.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        json.dump({"settings": {"lowest_source": 5, "typed": False}}, fh)       # written on the scale of five
    t.eq(wordstore.settings(*me.pair)["lowest_source"], 6, "its 5 meant everything")
    wordstore.set_settings(*me.pair, {"typed": True})
    with open(path) as fh:
        got = json.load(fh)
    t.eq((got["settings"]["lowest_source"], got["source_scale"]), (6, 6), "and is written so")
    s = wordstore.set_settings(*me.pair, {"lowest_source": 5})
    t.eq(s["lowest_source"], 5, "a 5 chosen now is sentences with no translation")
    me.look.eq(wordstore.settings(*me.pair)["lowest_source"], 5)
    with open(path, "w") as fh:
        json.dump({"settings": {"lowest_source": 3}}, fh)
    t.eq(wordstore.settings(*me.pair)["lowest_source"], 3, "1 to 4 are the same on both scales")


class Ratings(Case):
    pass


@test("store: the grades, as the specification has them")
@on(Ratings)
def _(t, me):
    seen = {"history": [{"at": "x"}], "state": {"state": "learning"}}
    r = wordstore.rating_of
    me.look.eq(r({"result": "right"}, seen), "good")
    me.look.eq(r({"result": "hint"}, seen), "hard")
    me.look.eq(r({"result": "wrong"}, seen), "again")
    me.look.eq(r({"result": "typo"}, seen), "again")
    me.look.eq(r({"result": "near"}, seen), None)
    me.look.eq(r({"result": "right"}, None), "easy")              # first sight
    me.look.eq(r({"result": "right", "first_sight": False}, None), "good")
    me.look.eq(r({"result": "hint"}, None), "hard")               # a hint is never first sight
    me.look.eq(r({"result": "self", "rating": "hard"}, seen), "hard")
    me.look.eq(r({"result": "typo", "override": True}, seen), "good")
    # "I was right" after a hint is right after the hint: Hard (lane L, point 3)
    me.look.eq(r({"result": "wrong", "override": True, "hinted": True}, None), "hard")
    with me.look.raises(wordstore.WordsError):
        r({"result": "self"}, seen)
    with me.look.raises(wordstore.WordsError):
        r({"result": "maybe"}, seen)


class Answers(Base):
    pass


@test("store: a file is written at each answer")
@on(Answers)
def _(t, me):
    me.look.eq(me.files(), [])
    r = wordstore.next(*me.pair, {}, T0)
    key = r["unit"]
    sizes = []
    now = T0
    for result in ("right", "wrong", "hint"):
        r = wordstore.next(*me.pair, {}, now, skip=()) if not sizes else r
        a = wordstore.answer(*me.pair, key, {"form": 1, "result": result, "ref": "tatoeba:1-1"}, now)
        s = me.sched(key)
        sizes.append(len(s["history"]))
        me.look.eq(s["state"], a["schedule"]["state"])
        now += timedelta(minutes=30)
    me.look.eq(sizes, [1, 2, 3])
    rows = me.sched(key)["history"]
    me.look.eq([x["rating"] for x in rows], ["easy", "again", "hard"])
    me.look.eq([x["before"] for x in rows], ["new", "review", "relearning"])
    me.look.eq(bool([n for n in os.listdir(me.sdir()) if n.endswith(".tmp")]), False)


@test("store: near writes nothing and override is recorded")
@on(Answers)
def _(t, me):
    r = wordstore.next(*me.pair, {}, T0)
    a = wordstore.answer(*me.pair, r["unit"], {"form": 2, "result": "near", "typed": "x"}, T0)
    me.look.eq(a["state"], "again")
    me.look.eq(me.files(), [])
    wordstore.answer(*me.pair, r["unit"], {"form": 2, "result": "typo", "override": True,
                                             "typed": "cnae"}, T0)
    row = me.sched(r["unit"])["history"][-1]
    me.look.eq((row["rating"], row["override"], row["typed"]), ("easy", True, "cnae"))


@test("store: a stale answer is refused")
@on(Answers)
def _(t, me):
    r = wordstore.next(*me.pair, {}, T0)
    wordstore.answer(*me.pair, r["unit"], {"form": 1, "result": "right"}, T0, reps=0)
    with me.look.raises(wordstore.Conflict) as e:
        wordstore.answer(*me.pair, r["unit"], {"form": 1, "result": "right"}, T0, reps=0)
    me.look.eq(e.exception.reason, "reviewed")


@test("store: the level is fixed when the word is first shown")
@on(Answers)
def _(t, me):
    wordstore.answer(*me.pair, "cane", {"form": 1, "result": "right"}, T0)
    me.look.eq((me.sched("cane")["level"], me.sched("cane")["rank"]), (1, 120))
    me.rebuild(lambda c: c.execute("UPDATE word SET level = 3, rank = 2000 WHERE key = 'cane'"))
    wordstore.answer(*me.pair, "cane", {"form": 1, "result": "right"}, T0 + timedelta(days=5))
    me.look.eq(me.sched("cane")["level"], 1)
    rows = {r["level"]: r for r in wordstore.levels(*me.pair, T0)["levels"]}
    me.look.eq(rows[1]["learning"] + rows[1]["known"], 1)
    me.look.eq(rows[3]["learning"] + rows[3]["known"], 0)


class OnTheDisk(Base):
    """WHAT IS SAID TO BE WRITTEN IS ON THE DISK (a0.8.8).  Each write of the store goes to a temp file, asks the disk to
    have the whole of it (os.fsync), and only then puts it in place: a power cut leaves the old file or the new one,
    never half of one.  The pages' suites answer without that wait (tests/words_harness.py no_disk_wait), so it is
    asserted here, for each of the store's three ways to write."""

    def placed(self, do):
        """What `do` put in place, by name; each asked of the disk first, with nothing written to it since."""
        asked, named = {}, []
        real_fsync, real_replace = os.fsync, os.replace

        def fsync(fd):
            st = os.fstat(fd)
            real_fsync(fd)
            asked[st.st_dev, st.st_ino] = st.st_size

        def replace(a, b):
            st = os.stat(a)
            self.look.eq(asked.get((st.st_dev, st.st_ino)), st.st_size, "%s is put in place before the disk was asked to have the whole of it" % os.path.basename(b))
            self.look.ok(st.st_size > 0)
            named.append(os.path.basename(b))
            return real_replace(a, b)
        with mock.patch.object(os, "fsync", fsync), mock.patch.object(os, "replace", replace):
            do()
        return named


@test("store: an answer a choice and a setting are on the disk before they are in place")
@on(OnTheDisk)
def _(t, me):
    said = []
    named = me.placed(lambda: said.extend(me.study(T0)))
    unit = said[0][0]["unit"]
    me.look.has(wordstore.file_of(unit), named)
    me.look.eq(me.placed(lambda: wordstore.keep_on_form1(*me.pair, unit, True, now=T0)), [wordstore.file_of(unit)])
    me.look.eq(me.placed(lambda: wordstore.set_settings(*me.pair, {"new_per_day": 7})), ["pair.json"])


@test("store: a file put back as it was is on the disk before it is in place")
@on(OnTheDisk)
def _(t, me):
    path = os.path.join(me.tmp, "back.json")
    me.look.eq(me.placed(lambda: wordstore._write_text(path, "{}\n")), ["back.json"])


@test("store: many files at once are on the disk before any is in place")
@on(OnTheDisk)
def _(t, me):
    # where sync_file_range serves (Linux) every file is written out and one fsync, the last's, flushes them all;
    # where it does not, each has its own (tests/test_words_list.py drives that one through "bring back")
    items = [(os.path.join(me.tmp, "many", "%d.json" % i), {"n": i}) for i in range(5)]
    done, real_out, real_fsync, real_replace = [], wordstore._write_out, os.fsync, os.replace

    def write_out(paths):
        ok = real_out(paths)
        done.append(("out", len(paths) if ok else 0))
        return ok

    def fsync(fd):
        real_fsync(fd)
        done.append(("fsync", os.fstat(fd).st_size))

    def replace(a, b):
        done.append(("place", os.path.basename(b)))
        return real_replace(a, b)
    with mock.patch.object(wordstore, "_write_out", write_out), mock.patch.object(os, "fsync", fsync), \
            mock.patch.object(os, "replace", replace):
        wordstore._write_many(items)
    first = [k for k, _ in done].index("place")
    me.look.eq([k for k, _ in done[first:]], ["place"] * 5)
    out = [n for k, n in done[:first] if k == "out"]
    fsyncs = [n for k, n in done[:first] if k == "fsync"]
    me.look.eq(len(out), 1)
    me.look.eq(len(fsyncs), 1 if out == [5] else 5)
    t.all(fsyncs, bool, "the disk is never asked while a file is still empty")


class Queue(Base):
    pass


@test("store: a fresh pair starts with comprehension")
@on(Queue)
def _(t, me):
    # a0.8.0 review (lane L, point 5): comprehension is the direction a fresh pair's SETTING starts at,
    # not the direction of its first exercise -- it outlives the first answer and a word kept on form 1
    wordstore.keep_on_form1(*me.pair, "pane", True, now=T0)
    r = wordstore.next(*me.pair, {}, T0)
    t.eq(r["exercise"]["direction"], "comprehension", "a choice-only file is not study")
    me.look.lacks("direction", wordstore.settings(*me.pair)["explicit"])
    wordstore.answer(*me.pair, r["unit"], {"form": r["post"]["form"], "result": "right"}, T0)
    cfg = wordstore.settings(*me.pair)
    t.eq((cfg["direction"], "direction" in cfg["explicit"]), ("comprehension", True), "the Settings show it chosen")
    for _ in range(3):
        r = wordstore.next(*me.pair, {}, T0)
        me.look.eq(r["exercise"]["direction"], "comprehension")
        wordstore.answer(*me.pair, r["unit"], {"form": r["post"]["form"], "result": "right"}, T0)
    t.eq(wordstore.next(*me.pair, {}, T0 + timedelta(days=3))["exercise"]["direction"], "comprehension", "the next day too")
    wordstore.set_settings(*me.pair, {"direction": "production"})
    me.look.eq(wordstore.next(*me.pair, {}, T0)["exercise"]["direction"], "production")
    wordstore.set_settings(*me.pair, {"direction": None})     # back to the default: a pair studied
    me.look.eq(wordstore.next(*me.pair, {}, T0)["exercise"]["direction"], "production")
    shutil.rmtree(me.sdir())
    wordstore.set_settings(*me.pair, {"direction": "production"})
    me.look.eq(wordstore.next(*me.pair, {}, T0)["exercise"]["direction"], "production")


@test("store: a pair studied before is left in production")
@on(Queue)
def _(t, me):
    wordstore.answer(*me.pair, "cane", {"form": 1, "result": "right"}, T0)
    wordstore.set_settings(*me.pair, {"direction": None})
    wordstore.answer(*me.pair, "gatto", {"form": 1, "result": "right"}, T0)
    me.look.lacks("direction", wordstore.settings(*me.pair)["explicit"])


@test("store: a filter holds for reviews and counts")
@on(Queue)
def _(t, me):
    # a0.8.0 review (lane L, point 1): "Travel, levels 2-3" or "Added by me" is the session chosen: its
    # reviews, its counts -- not every review of the pair
    for k in ("cane", "gatto", "pane", "correre"):
        wordstore.answer(*me.pair, k, {"form": 1, "result": "right"}, T0)
    later = T0 + timedelta(days=6)                  # every first interval is fuzzed, five days at most
    whole = wordstore.next(*me.pair, {}, later)
    me.look.eq((whole["kind"], whole["counts"]["review"]), ("review", 4))
    r = wordstore.next(*me.pair, {"topic": "noun.food"}, later)
    me.look.eq((r["kind"], r["unit"], r["counts"]["review"]), ("review", "pane", 1))
    r = wordstore.next(*me.pair, {"topic": "noun.animal"}, later, skip=["cane", "gatto"])
    t.eq(r["kind"], "new", "no review of another topic in its place")
    me.look.has(r["exercise"]["word"]["key"], {"topo", "lupo", "cagnolino", "cavallo"})
    r = wordstore.next(*me.pair, {"level": 2}, later)
    me.look.eq((r["kind"], r["unit"], r["counts"]["review"]), ("review", "correre", 1))
    r = wordstore.next(*me.pair, {"levels": [2, 3]}, later)
    me.look.eq(r["unit"], "correre")
    # a word's level is the one it had when first shown, as the Levels rows count it
    path = os.path.join(me.sdir(), wordstore.file_of("pane"))
    data = me.sched("pane")
    data["level"] = 2
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh)
    st = os.stat(path)
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + 10 ** 9))
    me.look.eq(wordstore.next(*me.pair, {"level": 2}, later)["counts"]["review"], 2)
    # Added by me: none added yet, so nothing -- not the pair's reviews
    r = wordstore.next(*me.pair, {"added": True}, later)
    me.look.eq((r["state"], r["counts"]["review"]), ("done", 0))
    wordstore.add_confirm(*me.pair, "uva", "grapes", now=later)
    r = wordstore.next(*me.pair, {"added": True}, later)
    me.look.eq((r["kind"], r["unit"]), ("added", "uva"))
    wordstore.answer(*me.pair, "uva", {"form": r["post"]["form"], "result": "wrong"}, later)
    r = wordstore.next(*me.pair, {"added": True}, later + timedelta(minutes=20))
    me.look.eq((r["kind"], r["unit"]), ("learning", "uva"))
    me.look.eq((r["counts"]["review"], r["counts"]["learning"]), (0, 1))
    # an added word waiting comes first under any filter (it ignores the level and topic filters)
    wordstore.add_confirm(*me.pair, "zanzara", "mosquito", "Una zanzara mi punge.", now=later)
    me.look.eq(wordstore.next(*me.pair, {"level": 2}, later)["unit"], "zanzara")


@test("store: new word limit and reviews first")
@on(Queue)
def _(t, me):
    wordstore.set_settings(*me.pair, {"new_per_day": 2})
    done = me.study(T0, n=5, flt={"topic": "noun.animal"})
    me.look.eq(len(done), 2)
    r = wordstore.next(*me.pair, {}, T0 + timedelta(minutes=1))
    me.look.eq(r["state"], "done")
    me.look.eq(r["counts"]["new"], 0)
    # six days on, the two are reviews, and come before new words (a word with no sentence, asked alone, waits
    # five days after a first right answer; the draw may bring one in: a0.8.5)
    later = T0 + timedelta(days=6)
    r = wordstore.next(*me.pair, {}, later)
    me.look.eq((r["kind"], r["counts"]["review"]), ("review", 2))
    wordstore.set_settings(*me.pair, {"reviews_per_day": 1})
    r = wordstore.next(*me.pair, {}, later)
    me.look.eq(r["counts"]["review"], 1)
    me.look.eq(wordstore.hub_counts(*me.pair, later)["due"], 1)
    me.study(later, n=1)
    r = wordstore.next(*me.pair, {}, later + timedelta(minutes=1))
    me.look.eq(r["kind"], "new")


@test("store: the lowest source leaves out words with no sentence of its rank")
@on(Queue)
def _(t, me):
    # a0.8.0 review (lane M): "Lowest source the door may use" set to Tatoeba only, and a word with
    # no Tatoeba pair was still brought in as new and taught from its gloss or its pictogram
    wordstore.set_settings(*me.pair, {"lowest_source": 1, "new_per_day": 50})
    with_pairs = {r[0] for r in sqlite3.connect(wordpack.path_for(*me.pair)).execute(
        "SELECT DISTINCT key FROM sent WHERE source = 1")}
    first = wordstore.next(*me.pair, {}, T0)
    me.look.eq(first["counts"]["new"], len(with_pairs))
    done = me.study(T0, n=40)
    me.look.eq({wordstore._base(r["unit"]) for r, _a in done}, with_pairs)
    me.look.eq(bool({r["exercise"]["form"] for r, _a in done} & {6, 7, 8}), False)
    # a word the learner added, with the meaning they typed, is theirs: it is still asked
    wordstore.add_confirm(*me.pair, "zanzara", "mosquito", now=T0)
    r = wordstore.next(*me.pair, {}, T0 + timedelta(minutes=5))
    me.look.eq((r["unit"], r["exercise"]["form"]), ("zanzara", 6))
    # rank 6 again: the word alone comes back
    wordstore.set_settings(*me.pair, {"lowest_source": 6})
    me.look.ok(wordstore.next(*me.pair, {}, T0 + timedelta(minutes=6))["counts"]["new"] > 0)


@test("store: sentences with no translation bring in only a word of one meaning")
@on(Queue)
def _(t, me):
    # source 5: a word whose only sentences have no translation is new at "lowest source" 5 when it has one
    # meaning (forno), never when it has several (riva: reviews only), and at 4 not at all
    me.rebuild(lambda c: None)
    F.italian(wordpack.path_for(*me.pair), extra=F.solo_words()).close()
    wordstore._PACKS.clear()
    for lowest, want in ((4, set()), (5, {"forno"})):
        wordstore.set_settings(*me.pair, {"lowest_source": lowest, "new_per_day": 50})
        wordstore._PACKS.clear()
        c = wordstore._open_pack(*me.pair)
        try:
            info = wordstore._pack_info(c, *me.pair)
            got = {k for _l, _r, k in wordstore._new_candidates(info, c, {}, {}, 0, set(), lowest)}
        finally:
            c.close()
        me.look.eq(got & {"forno", "riva"}, want, lowest)


@test("store: added words come first and outside the limit")
@on(Queue)
def _(t, me):
    wordstore.set_settings(*me.pair, {"new_per_day": 1, "direction": "production"})
    me.study(T0, n=1)
    me.look.eq(wordstore.next(*me.pair, {}, T0)["state"], "done")
    me.look.eq(wordstore.add_confirm(*me.pair, "Correre", "run", now=T0), {"state": "added", "key": "correre"})
    me.look.eq(wordstore.add_confirm(*me.pair, "zanzara", "mosquito", "Una zanzara mi punge.",
                                           now=T0 + timedelta(seconds=1)), {"state": "added", "key": "zanzara"})
    me.look.eq(wordstore.hub_counts(*me.pair, T0)["added"], 2)
    r = wordstore.next(*me.pair, {}, T0)
    me.look.eq((r["kind"], r["unit"]), ("added", "correre"))
    wordstore.answer(*me.pair, "correre", {"form": r["post"]["form"], "result": "right"}, T0)
    me.look.ok(me.sched("correre")["history"][0]["added"])
    r = wordstore.next(*me.pair, {}, T0)
    me.look.eq((r["kind"], r["unit"], r["exercise"]["form"]), ("added", "zanzara", 1))
    me.look.has("Una [[w]] mi punge.", r["exercise"]["markdown"])
    wordstore.answer(*me.pair, "zanzara", {"form": 1, "result": "right"}, T0)
    me.look.eq(wordstore.next(*me.pair, {}, T0)["state"], "done")
    topics = wordstore.topics(*me.pair, T0)["topics"]
    me.look.eq((topics[0]["topic"], topics[0]["name"], topics[0]["words"]), ("added", "Added by me", 2))


@test("store: an added word comes before the reviews due")
@on(Queue)
def _(t, me):
    # the specification, "Adding a word by hand" step 3: "goes to the front of the next session" --
    # before the reviews due, not after them (a0.8.0 review, point 8)
    me.study(T0, n=2, flt={"topic": "noun.animal"})
    later = T0 + timedelta(days=4)
    me.look.eq(wordstore.next(*me.pair, {}, later)["kind"], "review")
    wordstore.add_confirm(*me.pair, "zanzara", "mosquito", "Una zanzara mi punge.", now=later)
    wordstore.add_confirm(*me.pair, "correre", "run", now=later + timedelta(seconds=1))
    r = wordstore.next(*me.pair, {}, later)
    me.look.eq((r["kind"], r["unit"]), ("added", "zanzara"))
    wordstore.answer(*me.pair, r["unit"], {"form": r["post"]["form"], "result": "right"}, later)
    me.look.eq(wordstore.next(*me.pair, {}, later)["unit"], "correre")


@test("store: a typed meaning is kept as the learner's own")
@on(Queue)
def _(t, me):
    wordstore.add_confirm(*me.pair, "zanzara", "mosquito", own=True, now=T0)
    wordstore.add_confirm(*me.pair, "correre", "run", own=False, now=T0 + timedelta(seconds=1))
    me.look.ok(me.sched("zanzara")["added"]["own"] is True)
    me.look.ok(me.sched("correre")["added"]["own"] is False)
    r = wordstore.next(*me.pair, {}, T0)
    me.look.eq(r["unit"], "zanzara")
    me.look.has("typed by you", r["exercise"]["origin"]["says"])


@test("store: a word kept on the bank")
@on(Queue)
def _(t, me):
    # a0.8.0 review, point 5: the word's own choice, in its schedule files (synced as progress)
    # a word with sentences (the new word is drawn, a0.8.5: one with none is asked alone, never on form 1)
    wordstore.answer(*me.pair, "cane", {"form": 1, "result": "right"}, T0)
    first = [k for k in os.listdir(me.sdir())][0]
    word = wordstore.key_of(first)
    r = wordstore.keep_on_form1(*me.pair, word, True, now=T0)
    me.look.eq((r["on"], r["units"]), (True, [word]))
    me.look.eq(me.sched(word)["form1"], {"on": True, "at": wordstore._stamp(T0)})
    later = T0 + timedelta(days=30)
    # production asked for (the choice is about production: comprehension has no bank cloze), so the form is
    # asserted every time, never under an `if` the draw may skip
    wordstore.set_settings(*me.pair, {"direction": "production"})
    r = wordstore.next(*me.pair, {"topic": "noun.animal"}, later)
    me.look.eq((r["unit"], r["form1"]), (word, True))
    me.look.eq((r["exercise"]["direction"], r["exercise"]["form"]), ("production", 1))
    wordstore.keep_on_form1(*me.pair, word, False, now=T0 + timedelta(seconds=1))
    me.look.ok(me.sched(word)["form1"]["on"] is False)
    # a word never studied: the choice is kept in a file of its own, and the word is still offered as new
    wordstore.keep_on_form1(*me.pair, "pane", True, now=T0)
    me.look.ok(me.sched("pane")["form1"]["on"])
    # (the new word is drawn, a0.8.5: on some day of twenty it is pane)
    got = [wordstore.next(*me.pair, {"topic": "noun.food"}, T0 + timedelta(days=i, minutes=1)) for i in range(20)]
    got = [(r["kind"], r["unit"], r["form1"]) for r in got if r["unit"] == "pane"]
    me.look.ok(got)
    me.look.eq(set(got), {("new", "pane", True)})
    with me.look.raises(wordstore.WordsError):
        wordstore.keep_on_form1(*me.pair, "nonesiste", True, now=T0)
    page = wordstore.word_page(*me.pair, word)
    me.look.eq([u["form1"] for u in page["units"]], [False])


@test("store: a split part inherits the bank")
@on(Queue)
def _(t, me):
    wordstore.answer(*me.pair, "banca", {"form": 1, "result": "right", "trans": "bank"}, T0)
    wordstore.keep_on_form1(*me.pair, "banca", True, now=T0)
    later = T0 + timedelta(days=5)
    wordstore.next(*me.pair, {}, later)            # the split happens when the word is shown
    parts = [k for k in map(wordstore.key_of, os.listdir(me.sdir())) if k.startswith("banca|")]
    me.look.ok(parts)
    for k in parts:
        me.look.ok(me.sched(k)["form1"]["on"], k)


@test("store: a book topic is named by its title")
@on(Queue)
def _(t, me):
    # lane H saw `book:<slug>` on the pair's page: the pack keeps the titles (meta "shelf")
    def edit(c):
        c.executemany("INSERT INTO topic VALUES (?,?,?)",
                      [(k, "book:il-libro", "book:il-libro") for (k,) in
                       c.execute("SELECT key FROM word WHERE nsent > 0 LIMIT 12").fetchall()])
    me.rebuild(edit)
    before = {t["topic"]: t["name"] for t in wordstore.topics(*me.pair, T0, min_words=1)["topics"]}
    me.look.eq(before.get("book:il-libro"), "book:il-libro")     # an older pack: the address
    me.rebuild(lambda c: c.execute("INSERT OR REPLACE INTO meta VALUES ('shelf', ?)",
                                     (json.dumps({"book:il-libro": "Il libro"}),)))
    after = {t["topic"]: t["name"] for t in wordstore.topics(*me.pair, T0, min_words=1)["topics"]}
    me.look.eq(after.get("book:il-libro"), "Il libro")


@test("store: many reviews with nothing to make are passed over")
@on(Queue)
def _(t, me):
    # lane M's finding: a review nothing can be made of was skipped by calling next() again,
    # one call deeper per word -- past Python's recursion limit with enough of them
    os.makedirs(me.sdir(), exist_ok=True)
    st = dict(srs.new_state(), state="review", due=(T0 - timedelta(days=1)).isoformat(), interval=3, reps=2)
    n = sys.getrecursionlimit() + 200
    for i in range(n):
        with open(os.path.join(me.sdir(), wordstore.file_of("ignoto%04d" % i)), "w", encoding="utf-8") as fh:
            json.dump({"head": "ignoto%04d" % i, "trans": "", "level": 1, "state": st,
                       "history": [{"at": T0.isoformat(), "rating": "good"}]}, fh)
    wordstore.set_settings(*me.pair, {"reviews_per_day": 9999})
    r = wordstore.next(*me.pair, {}, T0)
    me.look.eq((r["state"], r["kind"]), ("ok", "new"))


@test("store: a word kept on the bank before study can be added")
@on(Queue)
def _(t, me):
    # a0.8.0 review (lane L, point 4a): a file holding only the choice is not study
    wordstore.keep_on_form1(*me.pair, "pane", True, now=T0)
    me.look.eq([(f["key"], f["studying"]) for f in wordstore.add_word(*me.pair, "pane")["found"]], [("pane", False)])
    r = wordstore.add_confirm(*me.pair, "pane", "bread", now=T0)
    me.look.eq(r, {"state": "added", "key": "pane"})
    s = me.sched("pane")
    t.eq((s["added"]["meaning"], s["form1"]["on"]), ("bread", True), "and it keeps the choice")
    r = wordstore.next(*me.pair, {}, T0)
    me.look.eq((r["kind"], r["unit"], r["form1"]), ("added", "pane", True))


@test("store: added and waiting says so")
@on(Queue)
def _(t, me):
    wordstore.add_confirm(*me.pair, "uva", "grapes", now=T0)
    f = wordstore.add_word(*me.pair, "uva")["found"][0]
    me.look.eq((f["studying"], f["unit"], f["waiting"]), (True, "uva", True))
    r = wordstore.add_confirm(*me.pair, "uva", "grapes", now=T0)
    me.look.eq((r["state"], r["key"], r["waiting"]), ("already", "uva", True))
    me.look.ok(wordstore.bring_forward(*me.pair, "uva", T0)["moved"] is False)
    wordstore.answer(*me.pair, "uva", {"form": 6, "result": "right"}, T0)
    f = wordstore.add_word(*me.pair, "uva")["found"][0]
    me.look.eq((f["studying"], f["unit"], f["waiting"]), (True, "uva", False))
    me.look.ok(wordstore.bring_forward(*me.pair, "uva", T0)["moved"] is True)


@test("store: added twice says already and brings forward")
@on(Queue)
def _(t, me):
    wordstore.answer(*me.pair, "cane", {"form": 1, "result": "right"}, T0)
    r = wordstore.add_confirm(*me.pair, "cani", "dog", now=T0)
    me.look.eq((r["state"], r["key"]), ("already", "cane"))
    me.look.eq(wordstore.hub_counts(*me.pair, T0)["due"], 0)
    wordstore.bring_forward(*me.pair, "cane", T0)
    me.look.eq(wordstore.hub_counts(*me.pair, T0)["due"], 1)
    me.look.eq(wordstore.next(*me.pair, {}, T0)["unit"], "cane")


@test("store: add word finds by word and by meaning")
@on(Queue)
def _(t, me):
    got = wordstore.add_word(*me.pair, "Cani")
    me.look.eq([(f["key"], f["by"]) for f in got["found"]], [("cane", "word")])
    got = wordstore.add_word(*me.pair, "dog")
    me.look.eq({f["key"] for f in got["found"]}, {"cane", "cagnolino"})
    me.look.eq(got["found"][0]["meanings"][0]["shown"], "dog")
    r = wordstore.add_confirm(*me.pair, "banca", "bench", now=T0)
    me.look.eq(r["key"], "banca|bench")      # the meaning chosen selects the sense
    # lane G: the meaning typed as English is, not as the pack keys it ("happy" is kept as "happi")
    got = wordstore.add_word(*me.pair, "Dogs")
    me.look.eq({f["key"] for f in got["found"]}, {"cane", "cagnolino"})
    me.look.eq({f["by"] for f in got["found"]}, {"meaning"})


@test("store: filters and the placement marker")
@on(Queue)
def _(t, me):
    r = wordstore.next(*me.pair, {"level": 2}, T0)
    me.look.eq(r["exercise"]["word"]["level"], 2)
    # the topic's words only, drawn (a0.8.5): over days, each of them, and no other
    got = {wordstore.next(*me.pair, {"topic": "verb.motion"}, T0 + timedelta(days=i))["exercise"]["word"]["key"]
           for i in range(20)}
    c = wordstore._open_pack(*me.pair)
    motion = wordstore._pack_info(c, *me.pair).topic_map(c)["verb.motion"]
    c.close()
    me.look.eq(got, set(motion))
    items = wordstore.placement_items(*me.pair, "s", n=6)["items"]
    me.look.eq([i["rank"] for i in items], sorted(i["rank"] for i in items))
    me.look.ok(all(":::exercise single-choice" in i["markdown"] for i in items))
    done = wordstore.placement_done(*me.pair, [
        {"rank": 120, "right": True}, {"rank": 140, "right": True}, {"rank": 160, "right": True},
        {"rank": 300, "right": False}, {"rank": 400, "right": True}, {"rank": 600, "right": False},
        {"rank": 620, "right": False}], T0)
    me.look.eq(done["rank"], 160)
    with open(os.path.join(wordstore.pair_dir(*me.pair), "pair.json")) as fh:
        me.look.eq(json.load(fh)["placement"]["rank"], 160)
    offered = {r["exercise"]["word"]["rank"] for r, _a in me.study(T0, n=20)}
    me.look.ok(offered and min(offered) > 160, offered)
    r = wordstore.next(*me.pair, {"below": True, "level": 1}, T0)
    me.look.ok(r["exercise"]["word"]["rank"] <= 160)
    rows = {x["level"]: x for x in wordstore.levels(*me.pair, T0)["levels"]}
    me.look.ok(rows[1]["placed"] > 0)


@test("store: blocked sentences are never offered")
@on(Queue)
def _(t, me):
    refs = [s["ref"] for s in wordstore.word_page(*me.pair, "cane")["sentences"]]
    for ref in refs[:-1]:
        wordstore.block(*me.pair, ref, "src", T0)
    me.look.eq(set(wordstore.blocked(*me.pair)), set(refs[:-1]))
    for i in range(10):
        ex = wordstore.next(*me.pair, {"topic": "noun.animal"}, T0 + timedelta(seconds=i),
                            skip={"topo", "gatto", "cavallo", "lupo", "cagnolino", "mela"})
        if ex["unit"] == "cane":
            me.look.eq(ex["exercise"]["sentence"], refs[-1])
    page = wordstore.word_page(*me.pair, "cane")
    me.look.eq(sum(s["blocked"] for s in page["sentences"]), len(refs) - 1)


class HiddenMeanings(Base):
    """fixes.md 29, the owner's answer of 2026-12-12: a meaning the exercises never show (trans_ok, gloss_ok) is not
    shown by the readers that skipped the checks either -- the add box, the word's page, the placement test and the
    tap cloud (wordspage.look_word)."""

    def hide(self):
        def edit(c):
            c.executemany("INSERT INTO register VALUES (?,?,?,?,?,?)", [("gatto", "cat", "vulgar", 1, 1.0, -1),
                                                                          ("gatto", "", "vulgar", 1, 1.0, -1),
                                                                          ("banca", "bench", "offensive", 0, 0.5, -1)])
        self.rebuild(edit)

    def readers(self):
        import wordspage
        f = {x["key"]: x for x in wordstore.add_word(*self.pair, "gatto")["found"]}["gatto"]
        page = wordstore.word_page(*self.pair, "gatto")
        bank = wordstore.word_page(*self.pair, "banca")
        look = wordspage.look_word(*self.pair, "gatto")
        html = wordspage.word_page(*self.pair, "gatto")
        items = [i for seed in "abcdefgh" for i in wordstore.placement_items(*self.pair, seed, n=20)["items"]]
        return {"add": (f["gloss"], [m["shown"] for m in f["meanings"]]),
                "page": (page["gloss"], [s["shown"] for s in page["senses"]]),
                "bank": [s["shown"] for s in bank["senses"]],
                "look": [m for e in look["entries"] if e.get("key") == "gatto" for m in e["meanings"]],
                "html": ("&ldquo;cat&rdquo;" in html, "<b>cat</b>" in html),
                "placed": any(i["key"] == "gatto" for i in items),
                "answers": {i["options"][i["answer"]] for i in items}}


@test("store: a hidden meaning is in no reader")
@on(HiddenMeanings)
def _(t, me):
    before = me.readers()
    me.look.eq(before["add"], ("cat", ["cat"]))
    me.look.has("bench", before["bank"])
    me.hide()
    got = me.readers()
    me.look.eq(got["add"], ("", []))
    me.look.eq(got["page"], ("", []))
    me.look.eq(got["bank"], ["bank"])
    me.look.eq(got["look"], [])
    me.look.eq(got["html"], (False, False))
    me.look.eq(before["html"], (True, True))
    me.look.eq(bool(got["placed"]), False)
    me.look.lacks("cat", got["answers"])
    me.look.lacks("bench", got["answers"])


class Splits(Base):
    pass


@test("store: split by the pack then merged back")
@on(Splits)
def _(t, me):
    wordstore.answer(*me.pair, "banca", {"form": 1, "result": "right", "trans": "bank"}, T0)
    me.look.eq(me.files(), ["banca%7Cbank.json", "banca%7Cbench.json", "banca.json"])
    for k in ("banca|bank", "banca|bench"):
        s = me.sched(k)
        me.look.eq((s["split"], s["state"]["interval"]), ("pack", 4))
    # the whole word rests: its unsorted sentence would keep a third schedule of banca alive;
    # it reviews the parts instead, from the meaning to the word (lane G)
    me.look.eq(me.sched("banca")["retired"], "split")
    later = T0 + timedelta(days=4)
    wordstore.set_settings(*me.pair, {"direction": "production", "new_per_day": 0})
    r = wordstore.next(*me.pair, {}, later, skip={"banca|bank"})
    me.look.eq(r["unit"], "banca|bench")
    # a part answered later is the newest; then the pack stops supporting the split
    wordstore.answer(*me.pair, "banca|bench", {"form": 2, "result": "wrong", "trans": "bench"}, later)
    me.rebuild(lambda c: c.execute("UPDATE trans SET split = 0 WHERE key = 'banca'"))
    wordstore.next(*me.pair, {}, later + timedelta(minutes=1))
    me.look.eq(me.sched("banca|bench")["retired"], "merged")
    me.look.eq(me.sched("banca|bank")["retired"], "merged")
    me.look.eq(me.sched("banca")["state"], me.sched("banca|bench")["state"])
    with me.look.raises(wordstore.Conflict):
        wordstore.answer(*me.pair, "banca|bench", {"form": 1, "result": "right"}, later)


@test("store: one answer on a split word is one word due today")
@on(Splits)
def _(t, me):
    # lane E: one wrong answer on banca (which the pack splits) made the due count jump to 3 --
    # banca, banca|bench and banca|bank all learning.  The part of the sentence's translation
    # goes on; the other part waits for tomorrow, as Anki buries a card's siblings
    wordstore.set_settings(*me.pair, {"direction": "production"})
    wordstore.answer(*me.pair, "banca", {"form": 1, "result": "wrong", "trans": "bench",
                                           "ref": "x"}, T0)
    me.look.eq(wordstore.hub_counts(*me.pair, T0 + timedelta(minutes=2))["due"], 1)
    r = wordstore.next(*me.pair, {}, T0 + timedelta(minutes=2))
    me.look.eq((r["unit"], r["kind"]), ("banca|bench", "learning"))
    me.look.eq(r["exercise"]["trans"], "bench")
    # the next day the other part comes, as the spec's split gave it the word's state
    tomorrow = T0 + timedelta(days=1, hours=1)
    units = set()
    for i in range(2):
        r = wordstore.next(*me.pair, {}, tomorrow, skip=units)
        units.add(r["unit"])
    me.look.has("banca|bank", units)


@test("store: split on evidence")
@on(Splits)
def _(t, me):
    me.rebuild(lambda c: c.execute("UPDATE trans SET split = 0 WHERE key = 'banca'"))
    now = T0
    for trans, result in (("bank", "right"), ("bench", "wrong"), ("bench", "wrong"), ("bench", "wrong")):
        a = wordstore.answer(*me.pair, "banca", {"form": 2, "result": result, "trans": trans}, now)
        now += timedelta(hours=1)
    me.look.eq(a["split"], "banca|bench")
    me.look.eq(me.sched("banca|bench")["split"], "evidence")
    # what is left of banca is drawn (the others skipped until it comes), and never as the sense split off
    skip = {"banca|bench"}
    for _ in range(12):
        r = wordstore.next(*me.pair, {}, now + timedelta(days=1), skip=skip)
        if r.get("state") != "ok" or r["unit"] == "banca":
            break
        skip.add(r["unit"])
    me.look.eq((r.get("state"), r.get("unit")), ("ok", "banca"), r)
    me.look.ok(r["exercise"]["trans"] != "bench")


class NoPack(Base):
    builder = None


@test("store: a missing pack is a state")
@on(NoPack)
def _(t, me):
    for got in (wordstore.next("it", "en", {}, T0), wordstore.levels("it", "en", T0),
                wordstore.topics("it", "en", T0), wordstore.placement_items("it", "en", "s")):
        me.look.eq((got["state"], got["pack"]), ("no pack", "missing"))
    me.look.eq(wordstore.hub_counts("it", "en", T0)["due"], 0)
    me.look.eq(wordstore.hub_stats(T0), {"pairs": 0, "due": 0, "by_pair": {}})
    me.look.eq(wordstore.add_word("it", "en", "cane")["state"], "no pack")
    me.look.eq(wordstore.add_confirm("it", "en", "cane", "dog", now=T0)["state"], "added")
    me.look.eq(wordstore.hub_stats(T0)["pairs"], 1)


@test("store: a pack of another format is not read")
@on(NoPack)
def _(t, me):
    F.italian(wordpack.path_for("it", "en")).close()
    c = sqlite3.connect(wordpack.path_for("it", "en"))
    c.execute("UPDATE meta SET value = '0' WHERE key = 'format'")
    c.commit()
    c.close()
    me.look.eq(wordstore.next("it", "en", {}, T0)["pack"], "out of date")


class OtherLanguages(Base):
    builder = None

    def run_pair(self, code, builder, word):
        self.pair = (code, "en")
        builder(wordpack.path_for(code, "en")).close()
        r = wordstore.next(code, "en", {}, T0)
        self.look.eq(r["state"], "ok")
        wordstore.answer(code, "en", word, {"form": 1, "result": "right"}, T0)
        self.look.has(wordstore.file_of(word), self.files())
        self.look.eq(wordstore.word_page(code, "en", word)["units"][0]["key"], word)
        return r


@test("store: Persian")
@on(OtherLanguages)
def _(t, me):
    me.run_pair("fa", F.persian, "سگ")
    me.look.eq(wordstore.add_confirm("fa", "en", "می‌کنم", "I do", now=T0)["key"], "میکنم")


@test("store: Japanese")
@on(OtherLanguages)
def _(t, me):
    me.run_pair("ja", F.japanese, "犬")


@test("store: Turkish")
@on(OtherLanguages)
def _(t, me):
    me.run_pair("tr", F.turkish, "ılık")
    me.look.eq(wordstore.add_confirm("tr", "en", "ILIK", "warm", now=T0)["state"], "already")
    me.look.eq(wordstore.add_confirm("tr", "en", "İstanbul", "Istanbul", now=T0)["key"], "istanbul")


class PosSplit(Base):
    """A WORD STUDIED WHOLE, THEN SPLIT BY PART OF SPEECH (a0.8.5, the seven points B; the owner's rule of
    2026-12-21): the part that keeps the word's first meaning keeps its schedule and its history, the other starts as
    new. A split of one part of speech (banca: bank and bench, both nouns) still gives each part the word's state."""

    def split_by_pos(self, pos_bench="verb", seat=None):
        def edit(c):
            c.execute("UPDATE trans SET split = 1 WHERE key = 'banca'")
            if seat:
                c.execute("INSERT INTO trans (key, trans, shown, n, dict_sense, split) VALUES ('banca', 'seat', 'seat', "
                          "3, -1, 1)")
            c.execute("CREATE TABLE IF NOT EXISTS meaning (key TEXT NOT NULL, trans TEXT NOT NULL, entry INTEGER NOT "
                      "NULL DEFAULT -1, line INTEGER NOT NULL DEFAULT -1, via TEXT NOT NULL DEFAULT '', unit TEXT NOT "
                      "NULL DEFAULT '', kind TEXT NOT NULL DEFAULT '')")
            c.execute("CREATE TABLE IF NOT EXISTS dentry (key TEXT NOT NULL, entry INTEGER NOT NULL, nth INTEGER NOT "
                      "NULL, head TEXT NOT NULL, sound TEXT NOT NULL DEFAULT '', pos TEXT NOT NULL DEFAULT '', parts "
                      "TEXT NOT NULL DEFAULT '', lines TEXT NOT NULL DEFAULT '[]', said TEXT NOT NULL DEFAULT '', "
                      "words TEXT NOT NULL DEFAULT '[]')")
            c.execute("DELETE FROM meaning WHERE key = 'banca'")
            c.execute("DELETE FROM dentry WHERE key = 'banca'")
            c.executemany("INSERT INTO meaning (key, trans, entry) VALUES ('banca', ?, ?)",
                          [("bank", 901), ("bench", 902)] + ([("seat", 903)] if seat else []))
            c.executemany("INSERT INTO dentry (key, entry, nth, head, pos) VALUES ('banca', ?, ?, 'banca', ?)",
                          [(901, 0, "noun"), (902, 1, pos_bench)] + ([(903, 2, seat)] if seat else []))
        self.rebuild(edit)

    def studied_whole(self):
        self.rebuild(lambda c: c.execute("UPDATE trans SET split = 0 WHERE key = 'banca'"))
        wordstore.answer(*self.pair, "banca", {"form": 1, "result": "right", "trans": "bank"}, T0)
        wordstore.answer(*self.pair, "banca", {"form": 1, "result": "right", "trans": "bank"}, T0 + timedelta(days=1))
        self.look.eq(self.files(), ["banca.json"])
        return self.sched("banca")


@test("store: the part with the first meaning keeps the schedule")
@on(PosSplit)
def _(t, me):
    whole = me.studied_whole()
    me.split_by_pos()
    wordstore.next(*me.pair, {"new_per_day": 0}, T0 + timedelta(days=60))
    bank, bench = me.sched("banca|bank"), me.sched("banca|bench")
    me.look.eq(bank["state"], whole["state"])
    me.look.eq(len(bank["history"]), len(whole["history"]))
    me.look.eq(bench["state"], srs.new_state())
    me.look.eq(bench["history"], [])


@test("store: a part of the keeper's own kind inherits")
@on(PosSplit)
def _(t, me):
    # the coordinator's answer (2026-12-21, پیش: ago and ahead both adverbs): only a part of ANOTHER part of speech
    # starts new; a second part of the keeper's kind inherits, as a split within one part of speech always did
    whole = me.studied_whole()
    me.split_by_pos("verb", seat="noun")
    wordstore.next(*me.pair, {"new_per_day": 0}, T0 + timedelta(days=60))
    bank, seat, bench = me.sched("banca|bank"), me.sched("banca|seat"), me.sched("banca|bench")
    me.look.eq((bank["state"], len(bank["history"])), (whole["state"], len(whole["history"])))
    me.look.eq(seat["state"], whole["state"])
    me.look.eq(seat["history"], [])
    me.look.eq(bench["state"], srs.new_state())


@test("store: one part of speech still inherits")
@on(PosSplit)
def _(t, me):
    whole = me.studied_whole()
    me.split_by_pos("noun")
    wordstore.next(*me.pair, {"new_per_day": 0}, T0 + timedelta(days=60))
    me.look.eq(me.sched("banca|bench")["state"], whole["state"])
