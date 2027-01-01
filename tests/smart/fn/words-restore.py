# SPDX-License-Identifier: GPL-3.0-or-later
"""A BACKUP PUT BACK WHOLE OR NOT AT ALL, AND NOTHING LEARNED AFTERWARDS LOST (a0.8.11; lib/storeswap.py and the five stores that go
through it: Words, somebody's export, Texts, what is kept with dictionary entries, the reviews): killed at every step, stuck on a file
that cannot be replaced, with a second Parseh starting, with the sync writing, with the clock gone back."""
import contextlib
import fcntl
import io
import json
import os
import shutil
import threading
import zipfile
from datetime import timedelta
from unittest import mock

from fn import test
import clock
import dictdoor
import glossreview
import otherstores
import scene
import storeswap
import synclock
import syncunits
import texts
import textsbackup
import words_fixture
import wordsbackup
import wordsentences
import wordsexport
import wordpack
import wordstore

W = scene.LOADED["words-rules"]
on, T0 = W.on, W.T0
PAIR = ("it", "en")
DAY = timedelta(days=1)
DOC = {"src": "Il cane dorme qui.", "dst": "The dog sleeps here.", "words": [
    {"at": 3, "len": 4, "key": "cane", "meaning": "dog", "ties": [[4, 3]]}]}


def tree(d):
    """{rel: bytes} of a store; the empty files that are its locks are nobody's data."""
    out = {}
    for here, _dirs, names in os.walk(str(d)):
        for n in names:
            if not n.endswith(".lock"):
                p = os.path.join(here, n)
                with open(p, "rb") as fh:
                    out[os.path.relpath(p, str(d))] = fh.read()
    return out


class One(W.Store):
    """One computer with the Italian pack; self.raw, its backup of the first day."""
    def setUp(self):
        super().setUp()
        wordstore.WORDS_DIR = os.path.join(self.tmp, "words")
        wordpack.CORPUS_DIR = os.path.join(self.tmp, "corpus")
        wordstore._SCHED.clear()
        wordstore._PACKS.clear()
        words_fixture.italian(wordpack.path_for(*PAIR)).close()
        self.root = wordstore.WORDS_DIR
        self.learn("alfa", "beta", at=T0)
        self.raw = self.backup()

    def learn(self, *words, at):
        for w in words:
            if wordstore._read_sched(wordstore.pair_dir(*PAIR), w) is None:
                wordstore.add_confirm(*PAIR, w, "meaning of " + w, now=at, own=True)
            wordstore.answer(*PAIR, w, {"form": 2, "result": "right"}, at)

    def has(self):
        """A word -> how many answers it has."""
        d = os.path.join(wordstore.pair_dir(*PAIR), "schedule")
        return {wordstore.key_of(n): len((wordstore._read_json(os.path.join(d, n)) or {}).get("history") or []) for n in sorted(os.listdir(d))}

    def backup(self, now=T0):
        path, _name, _notes = wordsbackup.pack(now)
        with open(path, "rb") as fh:
            return fh.read()

    def restore(self, now=T0 + 2 * DAY, raw=None):
        return wordsbackup.put_back(wordsbackup.read(raw or self.raw), now=now)

    def door(self):
        return {k: v for k, v in tree(self.root).items() if not k.startswith("saved")}

    def file(self, word):
        return os.path.join(self.root, "it-en", "schedule", wordstore.file_of(word))


def given_time(th, seconds=0.5):
    """A thread let run on the real clock: one held by a lock neither works nor waits for an hour (clock.py)."""
    clock._JOIN(th, seconds)


def failed(ask):
    """What it was refused with, in words, or None."""
    try:
        ask()
    except Exception as e:              # noqa: BLE001 -- whichever it is, its words are what is judged
        return str(e) or repr(e)
    return None


def stubborn(*names, times=10 ** 6):
    """os.replace that cannot put a file of these names in place from its `skip`-th time on."""
    real, left = os.replace, [times]

    def go(a, b, **k):
        if os.path.basename(str(b)) in names and left[0] > 0:
            left[0] -= 1
            raise PermissionError(13, "Permission denied", str(b))
        return real(a, b, **k)
    return go


# ------------------------------------------------------------------ 1: a file that cannot be replaced
@test("restore: a folder that takes no file refuses it, and what is learned afterwards stays at the next start")
@on(One)
def _(t, me):
    me.learn("alfa", "gamma", at=T0 + DAY)
    was, folder = me.door(), os.path.join(me.root, "it-en", "schedule")
    os.chmod(folder, 0o555)
    try:
        said = failed(me.restore)
    finally:
        os.chmod(folder, 0o755)
    t.ok(said, "it is refused", said)
    t.eq(me.door(), was, "nothing is changed")
    me.learn("alfa", "delta", at=T0 + 3 * DAY)
    learned = me.door()
    wordsbackup.recover()
    t.eq(me.has(), {"alfa": 3, "beta": 1, "gamma": 1, "delta": 1}, "the next start takes nothing of it")
    t.eq(me.door(), learned, "not a byte")


@test("restore: after one that failed, one that succeeds is not undone by the next start")
@on(One)
def _(t, me):
    me.learn("alfa", "gamma", at=T0 + DAY)
    with mock.patch("os.replace", stubborn("beta.json", "alfa.json")):
        failed(me.restore)
    me.restore()
    t.eq(me.has(), {"alfa": 1, "beta": 1}, "put back")
    wordsbackup.recover()
    t.eq(me.has(), {"alfa": 1, "beta": 1}, "and so after the next start")


@test("restore: a file that cannot go back is named, kept for the next start, and never put over what was learned since")
@on(One)
def _(t, me):
    me.learn("alfa", "beta", at=T0 + DAY)
    was, real = me.door(), os.replace
    done = []

    def go(a, b, **k):
        """alfa is put in place, beta fails; going back, alfa fails."""
        n = os.path.basename(str(b))
        if n == "beta.json" or (n == "alfa.json" and done):
            raise PermissionError(13, "Permission denied", str(b))
        done.extend([1] if n == "alfa.json" else [])
        return real(a, b, **k)
    with mock.patch("os.replace", go):
        said = failed(me.restore) or ""
    t.has(said, "it-en/schedule/alfa.json", "the one that could not go back is named")
    t.lacks(said, "beta", "and no other")
    t.eq(me.has(), {"alfa": 1, "beta": 2}, "the others are as they were")
    with mock.patch("os.replace", go):
        t.has(failed(me.restore) or "", "alfa.json", "while it is stuck no other backup is put in, and it is named again")
    t.eq(len(wordsbackup.saved()), 1, "one copy of before is kept: of what was there, never of what is stuck")
    t.eq(me.has(), {"alfa": 1, "beta": 2}, "with nothing changed")
    now = dict(me.door())
    wordsbackup.recover()
    t.eq(me.door(), was, "the next start puts it back")
    # the same, and the word is answered before that start
    for rel, b in now.items():
        os.makedirs(os.path.dirname(os.path.join(me.root, rel)), exist_ok=True)
        with open(os.path.join(me.root, rel), "wb") as fh:
            fh.write(b)
    me.learn("alfa", "zeta", at=T0 + 3 * DAY)
    wordsbackup.recover()
    t.eq(me.has(), {"alfa": 2, "beta": 2, "zeta": 1}, "answered since: it stays as it is now")
    t.has([json.loads(b)["history"] for k, b in tree(me.root).items() if k.startswith(".before-") and k.endswith("alfa.json")],
          json.loads(was["it-en/schedule/alfa.json"])["history"], "and what it was before is kept beside the store")


def plain(t, name, **files):
    """A store of plain files."""
    root = t.tmp / name
    for rel, text in files.items():
        p = root / rel.replace("_", "/")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    return root


@test("restore: going back tries again, leaves no folder of its own, and is asked only for what is left to do")
def _(t):
    real, n, lists, journal = (os.replace, os.unlink), [], [], storeswap._journal

    def once(work, ops):
        """The first list is written; for a second there is no room."""
        lists.append(ops)
        if len(lists) > 1:
            raise OSError(28, "No space left on device")
        journal(work, ops)

    def unlink(p, **k):
        if str(p).endswith("a/z"):
            raise PermissionError(13, "Permission denied", str(p))
        return real[1](p, **k)

    def replace(times):
        def go(a, b, **k):
            if str(b).endswith("a/x"):
                n.append(b)
                if 1 < len(n) <= times + 1:
                    raise PermissionError(13, "Permission denied", str(b))
            return real[0](a, b, **k)
        return go
    new = {"a/x": b"new", "b/c/w": b"new"}
    for times, name in ((1, "open a moment"), (99, "stuck")):
        n.clear()
        root = plain(t, name, a_x="x", a_y="y", a_z="z")
        with mock.patch("os.replace", replace(times)), mock.patch("os.unlink", unlink):
            said = failed(lambda: storeswap.apply(str(root), new, ["a/y", "a/z"])) or ""
        t.eq("stuck/a/x" in said, times == 99, name + ": named only if it stays")
        t.eq(sorted(p.name for p in root.iterdir() if not p.name.startswith(".swap")), ["a"], name + ": the folders made for it are gone")
        t.eq(tree(root / "a"), {"x": b"new" if times == 99 else b"x", "y": b"y", "z": b"z"}, name + ": the rest is as it was")
    t.eq(storeswap.left(str(root)), ["a/x"], "what is still open names it alone")
    (root / "a" / "y").unlink()                                     # the person takes a file away before the next start
    got = storeswap.recover(str(root))
    t.eq((got.back, got.left, tree(root / "a")), (["a/x"], [], {"x": b"x", "z": b"z"}), "then only the one that was stuck goes back")
    root = plain(t, "no room", a_x="x", a_y="y", a_z="z")
    n.clear()
    with mock.patch("os.replace", replace(99)), mock.patch("os.unlink", unlink), mock.patch.object(storeswap, "_journal", once):
        failed(lambda: storeswap.apply(str(root), new, ["a/y", "a/z"]))
    (root / "a" / "y").unlink()
    got = storeswap.recover(str(root))
    t.eq((got.left, tree(root / "a")), ([], {"x": b"x", "z": b"z"}), "nor does one that is done come back where the list could not be written again")
    root = plain(t, "refused", a_x="x")
    with mock.patch("os.replace", stubborn("w")):
        failed(lambda: storeswap.apply(str(root), new))
    t.eq(sorted(p.name for p in root.iterdir()), [".swap.lock", "a"], "nor is there a folder for a file that never came")


@test("restore: a file changed between the plan and the change stops it")
@on(One)
def _(t, me):
    me.learn("alfa", at=T0 + DAY)
    real = wordsbackup._save

    def save(now):
        got = real(now)
        with open(me.file("alfa"), "wb") as fh:                     # a hand that takes no lock (an editor, a file manager)
            fh.write(b'{"history": []}')
        return got
    with mock.patch.object(wordsbackup, "_save", save):
        t.has(failed(me.restore) or "", "it-en/schedule/alfa.json", "refused, and the file named")
    t.eq(me.has(), {"alfa": 0, "beta": 1}, "it is as that hand left it")


@test("restore: what the next start undoes waits for an answer being written")
@on(One)
def _(t, me):
    me.learn("alfa", "gamma", at=T0 + DAY)

    def cut(root, do):
        n = 0
        while not any(k.endswith(storeswap.JOURNAL) for k in tree(root)):
            with killed_at(n):
                do()
            n += 1
    with at(t, "wait") as top:
        r = texts.new_text("Il cane dorme.", "it", "en")
        raw = packed(textsbackup.pack)
        texts.change_text("italian", r["id"], title="changed")
        for name, root, do, lock, recover in (
                ("Words", me.root, me.restore, wordstore._lock(wordstore.pair_dir(*PAIR)), wordsbackup.recover),
                ("Texts", str(top / "texts"), lambda: textsbackup.restore(io.BytesIO(raw), True), texts._LOCK, textsbackup.recover)):
            cut(root, do)
            order = []
            th = threading.Thread(target=lambda: (recover(), order.append("undone")), daemon=True)      # noqa: B023 -- joined in the loop
            with lock:
                th.start()
                given_time(th)
                order.append("answer")
            given_time(th, 20)
            t.eq(order, ["answer", "undone"], name)


# ------------------------------------------------------------------ 2: a second Parseh starting
def beside(call, when):
    """Replaces os.replace: at the `when`-th file put in place another Parseh starts (a thread), which is given the time to do harm."""
    real, n, threads = os.replace, [0], []

    def go(a, b, **k):
        if os.sep + "new" + os.sep in str(a):
            n[0] += 1
            if n[0] == when:
                threads.append(threading.Thread(target=call, daemon=True))
                threads[0].start()
                given_time(threads[0])
        return real(a, b, **k)
    return go, threads


@test("restore: a second Parseh that starts while one is put back waits for it, and undoes nothing")
@on(One)
def _(t, me):
    me.learn("alfa", "beta", "gamma", at=T0 + DAY)
    go, threads = beside(wordsbackup.recover, 2)
    with mock.patch("os.replace", go):
        me.restore()
    given_time(threads[0], 20)
    t.eq(me.has(), {"alfa": 1, "beta": 1}, "the backup's, whole")
    t.lacks(" ".join(tree(me.root)), storeswap.PREFIX, "with nothing of it left")
    with at(t, "texts-two"):
        recs = [texts.new_text("Il cane dorme. Uno %d." % i, "it", "en") for i in range(3)]
        raw = packed(textsbackup.pack)
        for r in recs:
            texts.change_text("italian", r["id"], title="changed")
        go, threads = beside(textsbackup.recover, 2)
        with mock.patch("os.replace", go):
            textsbackup.restore(io.BytesIO(raw), True)
        given_time(threads[0], 20)
        t.eq([texts.read_text("italian", r["id"])["title"] for r in recs], [r["title"] for r in recs], "Texts likewise")


@test("restore: Texts and what is kept with dictionary entries are locked for another Parseh too")
def _(t):
    def busy(path):
        with open(path, "a+b") as fh:
            try:
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return True
        return False
    with at(t, "one") as top:
        for name, lock in (("texts", texts._LOCK), ("dictionary", dictdoor._LOCK)):
            (top / name).mkdir()
            with lock, lock:
                held = [n for n in os.listdir(top / name) if n.endswith(".lock") and busy(top / name / n)]
            t.eq(len(held), 1, "%s: a hidden file is held" % name)
            t.eq([n for n in held if busy(top / name / n)], [], "%s: and let go" % name)


# ------------------------------------------------------------------ 3, 4: the copies of before
@test("restore: presses that fail push no earlier copy out")
@on(One)
def _(t, me):
    me.learn("gamma", at=T0 + DAY)
    me.restore()
    first = [x["name"] for x in wordsbackup.saved()]
    me.learn("delta", at=T0 + 3 * DAY)
    with mock.patch.object(storeswap, "apply", side_effect=OSError(28, "No space left on device")):
        for i in range(7):
            t.ok(failed(lambda: me.restore(T0 + 4 * DAY + timedelta(minutes=i))), "press %d fails" % i)
    t.eq([x["name"] for x in wordsbackup.saved()], first, "the copy of before is there, and no other")
    was = me.door()
    with mock.patch.object(storeswap, "apply", side_effect=KeyboardInterrupt):
        for i in range(7):
            with contextlib.suppress(KeyboardInterrupt):
                me.restore(T0 + 5 * DAY + timedelta(minutes=i))
    me.restore(T0 + 6 * DAY)
    now = [x["name"] for x in wordsbackup.saved()]
    t.ok(first[0] in now and len(now) <= 3, "nor do presses that were killed", now)
    last = wordsbackup.read(wordsbackup.saved_path(now[0]))
    t.eq({"it-en/" + k: b for k, (b, _d) in last.pairs["it-en"].items()}, was, "the newest is what was here")


@test("restore: the copy just made stays though the clock went back, and the oldest made goes")
@on(One)
def _(t, me):
    made = []
    for i in range(7):
        me.learn("w%d" % i, at=T0 + DAY)
        at_ = T0 + 10 * DAY - timedelta(hours=i)               # each an hour earlier than the one before it
        name = me.restore(at_)["saved"]
        made.append(name)
        t.ok(name in [x["name"] for x in wordsbackup.saved()], "copy %d is there" % i, name)
    t.eq([x["name"] for x in wordsbackup.saved()], made[:1:-1], "the last five made, the newest first")


# ------------------------------------------------------------------ 5: what Parseh writes, Parseh reads
@test("restore: a backup with one very big file is read again")
@on(One)
def _(t, me):
    big = os.path.join(me.root, "it-en", "undo", "20260301T000000-0123abcd.json")
    os.makedirs(os.path.dirname(big), exist_ok=True)
    with open(big, "w") as fh:
        json.dump({"kind": "reset", "until": "2999-01-01T00:00:00+00:00", "pad": "x" * (40 << 20)}, fh)
    raw = me.backup()
    t.eq(failed(lambda: wordsbackup.read(raw)), None, "40 MB, the copy of a reset")
    with mock.patch.object(wordsbackup, "MAX_TOTAL", 1 << 20):
        t.has(failed(me.backup) or "", "1 MB", "one too big to be read again is not made, and it is said")
        t.ok(failed(lambda: me.restore(raw=raw)), "nor is anything put in over what could not be saved first")


@test("restore: what an export could not read back is left out of it, and said")
@on(One)
def _(t, me):
    wordsentences.save(*PAIR, DOC, now=T0)
    with mock.patch.object(wordstore, "SET_NAME_MAX", 200):
        sid = wordstore.make_set(*PAIR, "a very long name " * 6, now=T0)["id"]
        wordstore.put_in_set(*PAIR, sid, "gatto", now=T0)
    s = wordsexport.survey(*PAIR)
    choice = dict({g: [x["id"] for x in s[g]] for g in wordsexport.GROUPS}, said=True)
    path, _name, notes = wordsexport.pack(*PAIR, choice, now=T0)
    got = wordsexport.read(path)
    t.eq((len(got.doc["sentences"]), got.doc["sets"]), (1, []), "the file is read, without the one set")
    t.has(" ".join(notes), "a very long name", "which is named")
    with mock.patch.object(wordsexport, "MAX_ITEMS", 1):
        t.has(failed(lambda: wordsexport.pack(*PAIR, choice, now=T0)) or "", "at most 1 things", "and one of too many things is not made")


# ------------------------------------------------------------------ 6: names
@contextlib.contextmanager
def at(t, name):
    """The stores of the computer `name`, as tests/smart/fn/words-everything.py has them."""
    import books
    top = t.tmp / name
    (top / "books").mkdir(parents=True, exist_ok=True)
    with contextlib.ExitStack() as all_:
        for mod, attr, sub in ((books, "BOOKS_DIR", "books"), (glossreview, "STORE", "review"), (dictdoor, "STORE", "dictionary"), (texts, "STORE", "texts")):
            all_.enter_context(mock.patch.object(mod, attr, str(top / sub)))
        yield top


def packed(pack):
    path, _name, _notes = pack()
    with open(path, "rb") as fh:
        raw = fh.read()
    os.unlink(path)
    return raw


def rewritten(raw, edit):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        parts = {n: z.read(n) for n in z.namelist()}
    man = json.loads(parts.pop(otherstores.MANIFEST))
    edit(man, parts)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for n, b in dict(parts, **{otherstores.MANIFEST: json.dumps(man).encode()}).items():
            z.writestr(n, b)
    return out.getvalue()


def a_review(top, where="animals/abc123", word="one"):
    home = top / "review" / glossreview.name_of("text", where)
    (home / "folder").mkdir(parents=True, exist_ok=True)
    (home / "state.json").write_text(json.dumps({"v": glossreview.STATE_V, "surface": "text", "where": where, "asked": {"1": {"at": 1}}, "word": word}))
    (home / "folder" / "REVIEW.md").write_text(word)
    (home / "folder" / "answers.jsonl").write_text(word)
    return home


@test("restore: a name that leaves the store on any system is refused, by one rule")
def _(t):
    for bad in ("text-x/C:/evil.txt", "text-x/C:evil", "a//b", "../a", "a/../b", "/a", "a\\b", "a/.b", "a\x00", "", "a/" + "b" * 500):
        t.ok(failed(lambda: storeswap._target("/store", bad)), "refused: %r" % bad[:30])
    t.eq(storeswap._target("/store", "it-en/schedule/c%C3%A9.json"), "/store/it-en/schedule/c%C3%A9.json", "a store's own is not")
    with at(t, "six") as top:
        a_review(top)
        raw = packed(otherstores.pack_reviews)

        def evil(man, parts):
            name = next(iter(man["reviews"]))
            parts[name + "/C:/evil.txt"] = b"x"
            man["files"][name + "/C:/evil.txt"] = {"sha256": wordsbackup._sha(b"x"), "size": 1}
        shutil.rmtree(top / "review")
        said = failed(lambda: otherstores.restore_reviews(io.BytesIO(rewritten(raw, evil)), True))
        t.has(said or "", "nothing was changed", "a review with such a file is refused, in words")
        t.eq(tree(top / "review"), {}, "and nothing of it is written")


# ------------------------------------------------------------------ 7: a file here that cannot be read
@test("restore: a file here that cannot be read is not lost, and is named")
@on(One)
def _(t, me):
    me.learn("gamma", at=T0 + DAY)
    broken = {"gamma": b'{"history": [1, 2', "beta": b'{"history": {"not": "a list"}}', "alfa": b"\xff\xfe"}
    for w, b in broken.items():
        with open(me.file(w), "wb") as fh:
            fh.write(b)
    plan = wordsbackup.plan(wordsbackup.read(me.raw), now=T0)
    t.eq(sorted(plan.get("unread") or ()), ["it-en/schedule/%s.json" % w for w in sorted(broken)], "the sheet names them before it is pressed")
    out = me.restore()
    t.eq((me.has()["alfa"], me.has()["beta"]), (1, 1), "those the backup has are the backup's")
    t.eq(sorted(out.get("unread") or ()), ["it-en/schedule/%s.json" % w for w in sorted(broken)], "the answer names them")
    every = list(tree(me.root).values())
    for w, b in broken.items():
        t.ok(b in every, "%s: its bytes are on the disk as they were" % w)


@test("restore: adding what is missing keeps a file here that cannot be read beside the backup's")
@on(One)
def _(t, me):
    sid = wordstore.make_set(*PAIR, "Animals", now=T0)["id"]
    raw, p = me.backup(), os.path.join(me.root, "it-en", "sets", sid + ".json")
    with open(p, "wb") as fh:
        fh.write(b"{broken")
    wordsbackup.add(wordsbackup.read(raw), now=T0)
    t.eq(wordstore._read_json(p)["name"], "Animals", "the set is the backup's")
    t.ok(b"{broken" in tree(me.root).values(), "its bytes are on the disk")
    _path, _name, notes = wordsbackup.pack(T0)
    t.eq(notes, [], "and no later backup speaks of it again")


@test("restore: a text and a dictionary entry that cannot be read are kept beside the backup's")
def _(t):
    with at(t, "seven") as top:
        r = texts.new_text("Il cane dorme.", "it", "en")
        kept = top / "dictionary" / "it" / "kaikki-1.json"
        kept.parent.mkdir(parents=True)
        kept.write_text(json.dumps({"id": "kaikki:1", "headword": "cane", "translation": {"en": {"h": {"text": "x"}}}}))
        t_raw, d_raw = packed(textsbackup.pack), packed(otherstores.pack_dictionary)
        text = top / "texts" / "italian" / (r["id"] + ".json")
        for p in (text, kept):
            p.write_bytes(b"{broken")
        got = [textsbackup.restore(io.BytesIO(t_raw)), otherstores.restore_dictionary(io.BytesIO(d_raw))]
        t.ok(texts.read_text("italian", r["id"]), "the text is the backup's")
        t.eq(json.loads(kept.read_text())["headword"], "cane", "the entry too")
        for p, x in zip((text, kept), got):
            t.ok(any(q.read_bytes() == b"{broken" for q in p.parent.iterdir()), "%s: its bytes are beside it" % p.name)
            t.has(" ".join(x["warnings"]), p.name, "%s: and it is said" % p.name)
        t.eq(len(texts.list_texts()), 1, "the shelf shows one text")


# ------------------------------------------------------------------ 8: what was typed here
@test("restore: adding what is missing never replaces a meaning or a translation made here")
@on(One)
def _(t, me):
    shutil.rmtree(me.root)
    wordstore._SCHED.clear()
    wordstore.add_confirm(*PAIR, "alfa", "my own meaning", sentence="Mia frase.", now=T0 + DAY, own=True)
    wordsbackup.add(wordsbackup.read(me.raw), now=T0 + DAY)
    now = wordstore._read_sched(wordstore.pair_dir(*PAIR), "alfa")
    t.eq((now["added"]["meaning"], now["added"]["sentence"]), ("my own meaning", "Mia frase."), "what was typed here stays")
    t.eq(len(now["history"]), 1, "with the answers of the backup")
    t.eq(wordstore._read_sched(wordstore.pair_dir(*PAIR), "beta")["added"]["meaning"], "meaning of beta", "a word not here is the backup's")
    chunks = [{"fa": "x", "en": "y"}]
    with at(t, "eight") as top:
        texts.keep_sentence("it", "en", "Il cane.", {"chunks": chunks, "translation": {"text": "theirs"}}, "text:a/b")
        texts.new_text("Il cane.", "it", "en")
        raw = packed(textsbackup.pack)
        shutil.rmtree(top / "texts")
        texts.keep_sentence("it", "en", "Il cane.", {"translation": {"text": "mine"}}, "text:a/b")
        textsbackup.restore(io.BytesIO(raw))
        rec = texts.sentence("it", "en", "Il cane.")
        t.eq((rec["translation"]["text"], rec["chunks"]), ("mine", chunks), "a translation made here stays, and gets the chunks it lacked")


# ------------------------------------------------------------------ 9: the sync writing meanwhile
@test("restore: what the sync brings while a backup is put back waits for it, and is not written over unseen")
@on(One)
def _(t, me):
    me.learn("alfa", "gamma", at=T0 + DAY)
    with mock.patch.dict(syncunits.SHELVES, {"words": me.root}):
        for what, do in (("put back", me.restore), ("added", lambda: wordsbackup.add(wordsbackup.read(me.raw), now=T0))):
            real, order = wordsbackup._apply, []
            os.unlink(me.file("beta"))                          # so that either of them has something to write

            def sync():
                with synclock.sync_write("wordprog:it-en/alfa"):
                    order.append("sync")

            def apply(changes, *a):
                th = threading.Thread(target=sync, daemon=True)
                th.start()
                given_time(th)
                order.append("placed")
                got = real(changes, *a)
                threads.append(th)
                return got
            threads = []
            with mock.patch.object(wordsbackup, "_apply", apply):
                do()
            given_time(threads[0], 20)
            t.eq(order, ["placed", "sync"], "%s: the sync writes after it" % what)
        # and the other way round, with the two that hold several things at once: nobody waits for ever
        ends = []

        def quiet():
            with synclock.sync_write("wordset:it-en/0123abcd"), synclock.sync_write("wordprog:it-en/alfa"):
                me.learn("delta", at=T0 + 3 * DAY)
            ends.append("sync")
        th = threading.Thread(target=quiet, daemon=True)
        with wordstore._lock(wordstore.pair_dir(*PAIR)):
            th.start()
            with synclock.sync_write("wordprog:it-en/alfa"):        # a word forgotten on this device only: the pair first, then the sync
                pass
        me.restore()
        given_time(th, 20)
        t.eq(ends, ["sync"], "both end")
    with at(t, "nine") as top, mock.patch.dict(syncunits.SHELVES, {"texts": str(top / "texts")}):
        r = texts.new_text("Il cane.", "it", "en")
        order = []

        def sync_text():
            with synclock.sync_write("text:italian/" + r["id"]):
                order.append("sync")
        with texts._LOCK:
            th = threading.Thread(target=sync_text, daemon=True)
            th.start()
            given_time(th)
            order.append("texts")
        given_time(th, 20)
        t.eq(order, ["texts", "sync"], "a text likewise")


@test("restore: a version the sync kept for a day is put back after a backup, never in the middle of it")
def _(t):
    import synckeep
    t.stand()
    words_fixture.italian(wordpack.path_for(*PAIR)).close()
    wordstore.add_confirm(*PAIR, "alfa", "mine", own=True)
    kept = synckeep.keep("wordprog:it-en/alfa", "incoming", "a partner")["id"]
    order = []
    th = threading.Thread(target=lambda: (synckeep.put_back(kept), order.append("kept")), daemon=True)
    with wordstore._lock(wordstore.pair_dir(*PAIR)):
        th.start()
        given_time(th)
        order.append("backup")
    given_time(th, 20)
    t.eq(order, ["backup", "kept"], "it waits for the pair's lock")


@test("restore: a journal the disk lost stops nothing, and its copies are kept")
@on(One)
def _(t, me):
    me.learn("alfa", at=T0 + DAY)
    journal, n = [], 0
    while not journal:
        with killed_at(n):
            me.restore()
        journal, n = [k for k in tree(me.root) if k.endswith(os.sep + storeswap.JOURNAL)], n + 1
    with open(os.path.join(me.root, journal[0]), "wb") as fh:
        fh.write(b"\x00" * 64)
    wordsbackup.recover()
    t.ok([k for k in tree(me.root) if k.startswith(storeswap.BEFORE) and "old" in k], "the copies of what was there are kept", sorted(tree(me.root)))
    me.restore()
    t.eq(me.has(), {"alfa": 1, "beta": 1}, "and a backup can be put in")


@test("restore: a file that somebody writes while it is being replaced is theirs")
def _(t):
    root = str(t.tmp / "store")
    os.makedirs(os.path.join(root, "a"))
    for n in "xy":
        with open(os.path.join(root, "a", n), "w") as fh:
            fh.write("before")
    real = os.replace

    def go(a, b, **k):
        got = real(a, b, **k)
        if str(b).endswith(os.path.join("a", "x")):             # x is in place, and y is written by another hand
            with open(os.path.join(root, "a", "y"), "w") as fh:
                fh.write("learned")
        return got
    with mock.patch("os.replace", go):
        said = failed(lambda: storeswap.apply(root, {"a/x": b"new", "a/y": b"new"}))
    t.has(said or "", "a/y", "it is refused, and the file is named")
    t.eq(tree(root), {"a/x": b"before", "a/y": b"learned"}, "the one goes back, the other is as it was written")


# ------------------------------------------------------------------ killed at every step
class Killed(BaseException):
    pass


@contextlib.contextmanager
def killed_at(n):
    """A process that ends at its n-th change of the disk: nothing it would do after that is done."""
    left = [n]

    def cut(fn):
        def go(*a, **k):
            if left[0] <= 0:
                raise Killed()
            left[0] -= 1
            return fn(*a, **k)
        return go
    with contextlib.ExitStack() as all_:
        for name in ("replace", "unlink", "remove", "mkdir", "rmdir", "fsync"):
            all_.enter_context(mock.patch.object(os, name, cut(getattr(os, name))))
        try:
            yield left
        except Killed:
            left[0] = -1


def every_kill(t, name, root, do, recover, study):
    """`do` ended at each of its steps (and the start that undoes it ended too); then `study`, then another start."""
    was, keep, bad = tree(root), str(t.tmp / ("keep-" + name)), []
    shutil.copytree(root, keep)

    def fresh():
        shutil.rmtree(root)
        shutil.copytree(keep, root)
        wordstore._SCHED.clear()
    do()
    done = tree(root)
    t.ok(done != was, "%s: not cut, it is done" % name)
    n, undone = 0, 0
    saved = lambda d: {k: v for k, v in d.items() if not k.startswith("saved")}         # noqa: E731 -- the copy of before may be made already
    while True:
        fresh()
        with killed_at(n) as left:
            do()
        if left[0] >= 0:
            break
        with killed_at(n % 9):
            recover()
        recover()
        now = saved(tree(root))
        if now not in (saved(was), saved(done)):
            bad.append("step %d: neither what was nor what is put back" % n)
        undone += now == saved(was)
        wordstore._SCHED.clear()
        study()
        learned = tree(root)
        recover()
        if tree(root) != learned:
            bad.append("step %d: the next start changed what was learned" % n)
        n += 1
    t.ok(n > 15 and 5 < undone < n, "%s: it was cut at every step, before and after the last one" % name, (n, undone))
    t.eq(bad, [], "%s: whole or not at all at each, and what was learned afterwards stays" % name)


@test("restore: Words, killed at every step")
@on(One)
def _(t, me):
    me.learn("alfa", "gamma", at=T0 + DAY)
    every_kill(t, "words", me.root, me.restore, wordsbackup.recover, lambda: me.learn("alfa", "beta", "delta", at=T0 + 3 * DAY))


@test("restore: somebody's export taken in, killed at every step")
@on(One)
def _(t, me):
    wordsentences.save(*PAIR, DOC, now=T0)
    sid = wordstore.make_set(*PAIR, "Animals", now=T0)["id"]
    wordstore.put_in_set(*PAIR, sid, "gattaccio", meaning="ugly cat", own=True, now=T0)
    s = wordsexport.survey(*PAIR)
    path, _name, _notes = wordsexport.pack(*PAIR, dict({g: [x["id"] for x in s[g]] for g in wordsexport.GROUPS}, said=True), now=T0)
    with open(path, "rb") as fh:
        raw = fh.read()
    shutil.rmtree(me.root)
    wordstore._SCHED.clear()
    me.learn("omega", at=T0)
    every_kill(t, "export", me.root, lambda: wordsexport.take_in(wordsexport.read(raw), now=T0 + DAY), wordsbackup.recover,
               lambda: me.learn("omega", "alfa", at=T0 + 3 * DAY))


@test("restore: Texts, killed at every step")
def _(t):
    with at(t, "kill-texts") as top:
        recs = [texts.new_text("Il cane dorme. Uno %d." % i, "it", "en") for i in range(3)]
        texts.keep_sentence("it", "en", "Il cane dorme.", {"chunks": [{"fa": "x", "en": "y"}]}, "dictionary:kaikki:1")
        raw = packed(textsbackup.pack)
        for r in recs[:2]:
            texts.change_text("italian", r["id"], title="changed")
        texts.delete_text("italian", recs[2]["id"])
        n = [0]

        def study():
            n[0] += 1
            texts.change_text("italian", recs[0]["id"], title="later %d" % n[0])
            texts.keep_sentence("it", "en", "Il cane dorme.", {"translation": {"text": "later %d" % n[0]}}, "dictionary:kaikki:2")
        every_kill(t, "texts", str(top / "texts"), lambda: textsbackup.restore(io.BytesIO(raw), True), textsbackup.recover, study)


@test("restore: what is kept with dictionary entries and the reviews, killed at every step")
def _(t):
    def entry(top, i, said):
        p = top / "dictionary" / "it" / ("kaikki-%d.json" % i)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"id": "kaikki:%d" % i, "headword": "w%d" % i, "translation": {"en": {"h": {"text": said}}}}))
    with at(t, "kill-others") as top:
        for i in range(4):
            entry(top, i, "the backup's")
        raw = packed(otherstores.pack_dictionary)
        for i in range(3):
            entry(top, i, "changed")
        (top / "dictionary" / "it" / "kaikki-3.json").unlink()
        every_kill(t, "dictionary", str(top / "dictionary"), lambda: otherstores.restore_dictionary(io.BytesIO(raw), True),
                   lambda: storeswap.recover(str(top / "dictionary")), lambda: (entry(top, 0, "learned"), entry(top, 9, "learned")))
        homes = [a_review(top, "animals/abc12%d" % i, "the backup's") for i in range(2)]
        raw = packed(otherstores.pack_reviews)
        for i in range(2):
            a_review(top, "animals/abc12%d" % i, "changed")
        (homes[0] / "folder" / "more.txt").write_text("more")
        every_kill(t, "reviews", str(top / "review"), lambda: otherstores.restore_reviews(io.BytesIO(raw), True),
                   lambda: storeswap.recover(str(top / "review")), lambda: a_review(top, "animals/abc120", "learned"))
