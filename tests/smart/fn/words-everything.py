# SPDX-License-Identifier: GPL-3.0-or-later
"""THE BACKUP OF EVERYTHING'S SMALLER PARTS (a0.8.11; lib/otherstores.py, docs/words-files.md): what is kept with dictionary
entries, the reviews by an AI assistant, the transcripts that wait, the drafts; and that no store of Parseh's is in neither of its
two lists.  Two computers are two trees with every one of these stores in them."""
import contextlib
import hashlib
import io
import json
import os
import re
import zipfile
from pathlib import Path
from unittest import mock

from fn import test, ROOT
import asrpending
import books
import configbackup
import dictdoor
import drafts
import filmkind
import glossreview
import otherstores
import release
import textsbackup
import texts
import version
import wholebackup
import wordsbackup
import ytpages

NL = chr(10)
# folders git leaves alone that hold nothing of a person's: what building, testing and updating Parseh makes
MADE = set("/.cache/reader-meta/ .speech-release-build/ /.tmp/ __pycache__/ .runtime/ .parseh-update/ .claude/worktrees/ /dist/ html-guide/engine/vendor/ "
           "html-guide/.old-site/ _site/ audiobook/ markdown/app/static/fonts/ markdown/exlex/assets/fonts/ tests/fixtures/anki/build/ Parseh-Personal/ corpus/_dl/ "
           "/TODOs/".split()) | {"old stuff/", "test for books/"}


@contextlib.contextmanager
def at(t, name):
    """The stores of the computer `name`."""
    top = t.tmp / name
    for d in ("books", "youtube/videos", "config"):
        (top / d).mkdir(parents=True, exist_ok=True)
    to = ((books, "BOOKS_DIR", "books"), (ytpages, "VIDEOS", "youtube/videos"), (glossreview, "STORE", "review"), (dictdoor, "STORE", "dictionary"),
          (drafts, "STORE", "config/drafts.json"), (texts, "STORE", "texts"))
    with contextlib.ExitStack() as all_:
        for mod, attr, sub in to:
            all_.enter_context(mock.patch.object(mod, attr, str(top / sub)))
        yield top


def packed(part):
    got = otherstores.PACK[part]()
    if got is None:
        return None, []
    path, _name, notes = got
    with open(path, "rb") as fh:
        raw = fh.read()
    os.unlink(path)
    return raw, notes


def put_back(part, raw, replace=False):
    got = otherstores.RESTORE[part](io.BytesIO(raw), replace)
    return got["restored"], got["kept"], got["warnings"]


def inside(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        return {n: z.read(n) for n in z.namelist()}


def refused(t, ask, name):
    """It answers with a refusal, in words, and with nothing else."""
    try:
        ask()
    except wordsbackup.BackupError as e:
        t.ok(len(str(e)) > 20, name, str(e))
    else:
        t.ok(False, name, "it was taken")


def rewritten(raw, edit):
    parts = inside(raw)
    man = json.loads(parts.pop(otherstores.MANIFEST))
    edit(man, parts)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for n, b in dict(parts, **{otherstores.MANIFEST: json.dumps(man).encode()}).items():
            z.writestr(n, b)
    return out.getvalue()


def write(p, doc):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(doc if isinstance(doc, str) else json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    return p


def tree(d):
    return {p.relative_to(d).as_posix(): p.read_bytes() for p in sorted(d.rglob("*")) if p.is_file()} if d.is_dir() else {}


# ------------------------------------------------------------------ no store is forgotten
@test("everything: every store of Parseh's goes in a part, or is left out with its reason")
def _(t):
    held = dict(wholebackup.HOLDS)
    left = dict(wholebackup.LEFT_OUT, **{"config/" + n: w for n, w in configbackup.LEFT_OUT})
    parts = {*wholebackup.PARTS, *wholebackup.MORE, "cards", "clips"}
    known = {n.rstrip("/") for n in (*held, *left)}
    t.eq(set(held.values()) - parts, set(), "each part named is one of the backup's")
    t.eq(parts - set(held.values()), set(), "and each of its parts holds a store")
    t.eq([n for n, w in left.items() if len(w) < 15], [], "a reason is said for each left out")
    code = [p for top in ("lib", "youtube/lib", "markdown/app", "markdown/exlex") for p in (ROOT / top).glob("*.py")] + [ROOT / "serve.py"]
    found = set()
    for p in code:
        s = p.read_text(encoding="utf-8", errors="replace")
        found |= set(re.findall(r"""["']config["']\s*[,/]\s*["']([\w.-]+)["']""", s))
        found |= set(re.findall(r"""dirname\([^\n]*STORE[^\n]*?\),\s*["']([\w.-]+)["']""", s))
    t.ok({"prefs.json", "peers.json", "sync", "answers", "tasks"} <= found, "the sources were read", sorted(found))
    t.eq(sorted(n for n in found if "config/" + n not in known), [], "every store in config/ is in one of the two lists")
    said = set(re.findall(r"config/[\w-]+\.json", " ".join(version.what(f) for f in version.FORMATS)))
    t.eq(sorted(said - known), [], "and every one that has a number")
    t.eq(sorted(n for n in release.CONTENT if n != "config/" and n.rstrip("/") not in known), [], "every folder of a person's things, likewise")
    ignored = [x.strip() for x in (ROOT / ".gitignore").read_text(encoding="utf-8").split(NL)]
    ignored = {x for x in ignored if x.endswith("/") and "*" not in x and not x.startswith("#")} - MADE
    t.ok(len(ignored) > 15, "the list of what git leaves alone was read", ignored)
    t.eq(sorted(x for x in ignored if x.strip("/") not in known), [], "and every folder that is never committed")


# ------------------------------------------------------------------ what is kept with the dictionaries' entries
def entry(top, name, eid, word, **kinds):
    return write(top / "dictionary" / "it" / (name + ".json"), dict({"id": eid, "headword": word, "lang": "it"}, **kinds))


@test("everything: a dictionary entry's translation goes along, an online dictionary's stays")
def _(t):
    with at(t, "one") as one:
        entry(one, "aa", "kaikki:7", "cane", translation={"en": {"h1": {"text": "a dog", "at": 1}, "h2": {"text": "a cur", "at": 1}}})
        entry(one, "bb", "kaikki:8", "gatto", gloss={"en": {"h3": {"chunks": [], "at": 1}}})
        entry(one, "online.cc", "online.treccani:cane", "cane", translation={"en": {"h": {"text": "SECRETLY FETCHED", "at": 1}}})
        entry(one, "dd", "zh.moe:3", "yi", translation={"en": {"h": {"text": "NEVER DERIVED", "at": 1}}})
        write(one / "dictionary" / "online" / "it.json", {"a": "SECRETLY FETCHED"})
        write(one / "dictionary" / "presses.json", {"pace": 1})
        raw, notes = packed("dictionary")
    got = inside(raw)
    t.eq(sorted(set(got) - {otherstores.MANIFEST}), ["it/aa.json", "it/bb.json"], "the two entries of dictionaries held here")
    t.ok(not any(re.search(b"SECRETLY|NEVER DERIVED", b) for b in got.values()), "nothing of an online dictionary's, nor of one never derived from")
    t.has(" ".join(notes), "2 entries", "and it is said")
    with at(t, "two") as two:
        mine = entry(two, "aa", "kaikki:7", "cane", translation={"en": {"h1": {"text": "my dog", "at": 9}}})
        t.eq(put_back("dictionary", raw), (["cane", "gatto"], [], []), "on another computer both are put back")
        now = lambda: json.loads(mine.read_text(encoding="utf-8"))["translation"]["en"]
        t.eq({k: v["text"] for k, v in now().items()}, {"h1": "my dog", "h2": "a cur"}, "the text translated here stays, the other is added")
        t.eq(put_back("dictionary", raw), ([], ["cane", "gatto"], []), "again: nothing to do")
        put_back("dictionary", raw, True)
        t.eq(now()["h1"]["text"], "a dog", "with Replace, the backup's")
        was = tree(two)
        bad = rewritten(raw, lambda m, p: p.update({"it/aa.json": b"{}"}))
        refused(t, lambda: put_back("dictionary", bad), "a damaged one is refused")

        def online(m, p):
            b = json.dumps({"id": "online.x:y", "translation": {"en": {}}}).encode()
            p["it/zz.json"], m["files"]["it/zz.json"] = b, {"sha256": hashlib.sha256(b).hexdigest(), "size": len(b)}
        refused(t, lambda: put_back("dictionary", rewritten(raw, online)), "and one that holds an online entry")
        refused(t, lambda: put_back("dictionary", rewritten(raw, lambda m, p: m.update(format="parseh-personal-backup/2"))), "and a newer one")
        refused(t, lambda: put_back("drafts", raw), "and one of another kind")
        t.eq(tree(two), was, "nothing was touched")
    with at(t, "none"):
        t.eq(packed("dictionary")[0], None, "a computer with none has no such part")


# ------------------------------------------------------------------ the reviews
def review(top, surface, where, **more):
    name = glossreview.name_of(surface, where)
    home = top / "review" / name
    write(home / "state.json", dict({"v": glossreview.STATE_V, "surface": surface, "where": where, "code": "it", "gloss": "en", "asked": {"1": {"at": 1}}}, **more))
    write(home / "folder" / "REVIEW.md", "Parseh request · parseh-review" + NL + "Work in " + str(home / "folder") + NL)
    write(home / "folder" / "chunks.jsonl", '{"n": 1}' + NL)
    return name


@test("everything: a review is taken up again on another computer, filed where its book is there")
def _(t):
    with at(t, "one") as one:
        for b in ("italian/pinocchio", "italian/gone-there", "italian/gone-here"):
            (one / "books" / b).mkdir(parents=True)
        names = {b: review(one, "book", str(one / "books" / b)) for b in ("italian/pinocchio", "italian/gone-there", "italian/gone-here")}
        review(one, "text", "animals/abc123")
        (one / "books" / "italian" / "gone-here").rmdir()
        raw, notes = packed("reviews")
    t.has(" ".join(notes), "1 review was left out", "one of a book not on the shelf any more is left out, and said")
    with at(t, "two") as two:
        book = two / "books" / "italian" / "pinocchio"
        book.mkdir(parents=True)
        restored, kept, warnings = put_back("reviews", raw)
        t.eq((sorted(restored), kept), (["abc123 (text)", "pinocchio (book)"], []), "the book's and the text's")
        t.eq(len(warnings), 1, "the one whose book is not here is named")
        t.has(warnings[0], "italian/gone-there", "by its book")
        st = glossreview._load(os.path.join(glossreview._home("book", str(book)), "state.json"))
        t.eq((st or {}).get("where"), str(book), "Parseh finds it under this computer's own folder")
        t.ok(glossreview.name_of("book", str(book)) != names["italian/pinocchio"], "which another computer names otherwise")
        says = (two / "review" / glossreview.name_of("book", str(book)) / "folder" / "REVIEW.md").read_text(encoding="utf-8")
        t.has(says, str(two / "review"), "its request names the folder here")
        t.lacks(says, str(one), "and no longer the other computer's")
        extra = write(two / "review" / glossreview.name_of("book", str(book)) / "folder" / "answers.jsonl", "mine")
        restored, kept, _w = put_back("reviews", raw)
        t.eq((restored, sorted(kept)), ([], ["abc123 (text)", "pinocchio (book)"]), "again: both kept")
        t.ok(extra.is_file(), "the one here is as it was")
        put_back("reviews", raw, True)
        t.ok(not extra.is_file(), "with Replace it is the backup's, whole")
        newer = rewritten(raw, lambda m, p: [(p.update({n: b}), m["files"][n].update(sha256=hashlib.sha256(b).hexdigest())) for n in list(p) if n.endswith("state.json")
                                             for b in [p[n].replace(b'"v": %d' % glossreview.STATE_V, b'"v": 99')]])
        was = tree(two)
        t.eq(put_back("reviews", newer, True)[0], [], "one of a newer Parseh takes no place of one here")
        t.eq(tree(two), was, "not even with Replace")
        bad = rewritten(raw, lambda m, p: [x.update(where="../../out") for x in m["reviews"].values() if x["surface"] == "book"])
        refused(t, lambda: put_back("reviews", bad), "a place outside the shelf is refused")


@test("everything: a review of an online dictionary's entry stays on its computer")
def _(t):
    with at(t, "one") as one:
        for i, source in enumerate(("online.treccani", "zh.moe")):
            home = one / "review" / ("entry-x-%06d" % i)
            write(home / "state.json", {"v": glossreview.STATE_V, "surface": "entry", "where": "it/en/%s:cane" % source, "source": source, "word": "cane", "asked": {"1": {}}})
        raw, _notes = packed("reviews")
        t.eq(raw, None, "neither it nor one of a dictionary never derived from")


# ------------------------------------------------------------------ the transcripts that wait
def waiting(top, token, **job):
    text = "0:00" + NL + "Ciao." + NL
    job = dict({"id": token, "kind": "youtube", "source": {"kind": "youtube", "id": "dQw4w9WgXcQ"}, "text": text, "review_draft": {"manual_edits": {"s0w1": "ciao"}},
                "review_evidence": {"source_sha256": hashlib.sha256(text.encode()).hexdigest()}}, **job)
    return write(top / "youtube/videos/.pending-transcriptions" / (token + ".json"), {"format_version": 1, "job": job, "timings": None, "wave": None})


def film(p, body=b"a film " * 400):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(body)
    st = p.stat()
    return {"kind": "film", "source": {"kind": "film", "path": str(p)}, "film": [st.st_size, st.st_mtime_ns, st.st_ino]}


A, B, C, D = ("Waiting%09d" % n for n in range(4))


@test("everything: a transcript waiting for its review goes on elsewhere, with its film or its sound")
def _(t):
    import sttjobs
    with at(t, "one") as one:
        waiting(one, A, **film(t.tmp / "mine" / "Holiday in Rome.mp4"))
        p = waiting(one, B)
        p.with_suffix(".pcm").write_bytes(b"sound" * 900)
        waiting(one, C, **dict(film(t.tmp / "mine" / "moved.mp4"), film=[1, 2, 3]))
        d = waiting(one, D)
        write(d, dict(json.loads(d.read_text(encoding="utf-8")), for_job="j1"))
        raw, notes = packed("transcripts")
    t.has(" ".join(notes), "1 transcript made for another device", "one made for a device stays with it")
    t.has(" ".join(notes), "1 transcript was left out", "one whose film was changed cannot go on, and that is said")
    os.rename(t.tmp / "mine", t.tmp / "elsewhere")
    with at(t, "two") as two:
        t.eq(put_back("transcripts", raw), (["Holiday in Rome.mp4", "dQw4w9WgXcQ"], [], []), "both are put back")
        job = asrpending.load(A)["job"]
        t.ok(sttjobs._review_source_current(job), "the review of the film can go on", job["source"])
        where = job["source"]["path"]
        with open(where, "rb") as fh:
            t.eq(fh.read(), b"a film " * 400, "with the film itself")
        t.eq(os.path.basename(where), "Holiday in Rome.mp4", "under its own name")
        t.eq(job["review_draft"], {"manual_edits": {"s0w1": "ciao"}}, "what was corrected so far is there")
        t.eq(asrpending.audio_path(B).read_bytes(), b"sound" * 900, "and the other's sound")
        t.eq([oct(asrpending.path(x).stat().st_mode & 0o777) for x in (A, B)] + [oct(asrpending.audio_path(B).stat().st_mode & 0o777)], ["0o600"] * 3, "readable by this user only")
        later = os.path.getmtime(where) + 30 * 86400
        filmkind.sweep(ytpages.VIDEOS, later)
        t.ok(os.path.isfile(where), "a month later the film still waits with its transcript")
        t.eq(put_back("transcripts", raw)[:2], ([], ["Holiday in Rome.mp4", "dQw4w9WgXcQ"]), "again: kept")
        asrpending.remove(A)
        filmkind.sweep(ytpages.VIDEOS, later)
        t.ok(not os.path.isfile(where), "the review used or discarded, the film goes as any that was sent does")
        mine = waiting(two, B, review_draft={"manual_edits": {"s0w1": "mine"}})
        put_back("transcripts", raw, True)
        t.has(mine.read_text(encoding="utf-8"), '"ciao"', "with Replace, the backup's")


@test("everything: a name that is no file's on another system stops no backup, and leads nowhere")
def _(t):
    with at(t, "one") as one:
        waiting(one, A, **film(t.tmp / "mine" / "Act 1: the forest?.mp4"))
        raw, _n = packed("transcripts")
        write(one / "cards" / "italian" / "deck" / "one.json", "{}")
        write(one / "cards" / "italian" / "deck" / "a: b.json", "{}")
        path, _name, notes = wholebackup.pack(wholebackup.Env({}, {}, str(one / "cards"), str(one / "clips")))
    os.rename(t.tmp / "mine", t.tmp / "elsewhere")
    try:
        with wholebackup.check(path)[0] as zf:
            t.eq([n for n in zf.namelist() if n.startswith("cards/")], ["cards/italian/deck/one.json"], "the backup of everything can be read again")
    finally:
        os.unlink(path)
    t.has(" ".join(notes), "cards/italian/deck/a: b.json is not in this backup", "and says which card's file is not in it")
    with at(t, "two"):
        put_back("transcripts", raw)
        t.eq(os.path.basename(asrpending.load(A)["job"]["source"]["path"]), "Act 1_ the forest_.mp4", "the film is put where it waits, under a name every system takes")


@test("everything: a film that is where it was is not copied")
def _(t):
    path = t.tmp / "mine" / "Rome.mp4"
    with at(t, "one") as one:
        waiting(one, A, **film(path))
        raw, _n = packed("transcripts")
        asrpending.remove(A)
        put_back("transcripts", raw)
        t.eq(asrpending.load(A)["job"]["source"]["path"], str(path), "the transcript names the person's own film")
        t.ok(not os.path.isdir(filmkind.staging(ytpages.VIDEOS)), "and there is no second copy")


@test("everything: a transcript whose film is damaged in the backup is named, and the others put back")
def _(t):
    with at(t, "one") as one:
        waiting(one, A, **film(t.tmp / "mine" / "Rome.mp4"))
        waiting(one, B)
        raw, _n = packed("transcripts")
    os.unlink(t.tmp / "mine" / "Rome.mp4")
    bad = rewritten(raw, lambda m, p: p.update({"films/%s/Rome.mp4" % A: b"other"}))
    with at(t, "two") as two:
        restored, _kept, warnings = put_back("transcripts", bad)
        t.eq(restored, ["dQw4w9WgXcQ"], "the sound one")
        t.has(" ".join(warnings), re.compile("Rome.mp4.*damaged"), "the other is named")
        t.ok(not asrpending.path(A).exists(), "and is not listed as waiting")
        t.eq([p for p in tree(two) if "Rome" in p], [], "nothing of it is left behind")
        up = rewritten(raw, lambda m, p: p.update({"%s.json" % A: b"[]"}))
        was = tree(two)
        refused(t, lambda: put_back("transcripts", up), "a list that does not fit its files is refused whole")
        t.eq(tree(two), was, "with nothing touched")


# ------------------------------------------------------------------ the drafts
@test("everything: what was being typed is there again, and pushes nothing out")
def _(t):
    long = "x" * (drafts.SIDE_FROM + 10)
    with at(t, "one"):
        drafts.put("markdown:one", {"text": "ciao"})
        drafts.put("studio:long", {"text": long})
        raw, _n = packed("drafts")
    with at(t, "two"):
        drafts.put("markdown:one", {"text": "mine"})
        t.eq(put_back("drafts", raw), (["studio:long"], ["markdown:one"], []), "the one that is not here")
        t.eq([drafts.get(k)["value"]["text"] == v for k, v in (("studio:long", long), ("markdown:one", "mine"))], [True, True], "the long one whole, the one here as it was")
        put_back("drafts", raw, True)
        t.eq(drafts.get("markdown:one")["value"]["text"], "ciao", "with Replace, the backup's")
    with at(t, "full"):
        for i in range(drafts.MAX_DRAFTS - 1):
            drafts.put("here:%d" % i, {"text": "h"})
        restored, _kept, warnings = put_back("drafts", raw)
        t.eq(len([x for x in drafts.keys() if x["key"].startswith("here:")]), drafts.MAX_DRAFTS - 1, "where there is room for one only, none of this device's goes")
        t.eq(restored, ["studio:long"], "the newest is put back")
        t.has(" ".join(warnings), "1 draft was left out", "the other is counted")


# ------------------------------------------------------------------ the texts
@test("everything: a sentence of an online dictionary's entry is not in the backup of Texts")
def _(t):
    rec = lambda: {"chunks": [{"fa": "x", "en": "y"}], "translation": {"text": "y", "by": "z"}}
    with at(t, "one"):
        for s, src in (("Il cane fetched.", "dictionary:online.treccani:cane#0"), ("Il gatto local.", "dictionary:kaikki:8"),
                       ("Both of them.", "dictionary:online.treccani:cane#1"), ("Both of them.", "text:a/b")):
            texts.keep_sentence("it", "en", s, rec(), src)
        path, _name, notes = textsbackup.pack()
    with zipfile.ZipFile(path) as z:
        every = {n: z.read(n).decode("utf-8") for n in z.namelist()}
    os.unlink(path)
    text = NL.join(v for n, v in every.items() if n != textsbackup.MANIFEST)
    t.lacks(text, "fetched", "it is not in it")
    t.has(text, "Il gatto local.", "one of a dictionary held here is")
    t.has(text, "Both of them.", "so is one that is also in a text of the person's")
    t.lacks(text, "online.treccani", "without the online entry's name")
    t.has(" ".join(notes), "1 sentence was", "and it is said")


# ------------------------------------------------------------------ the whole, through its door
@test("everything: the four parts travel in the backup of everything and come back through its door")
def _(t):
    d = t.door()
    top = d.serve.ROOT
    kept = write(Path(top) / "dictionary/it/aa.json", {"id": "kaikki:7", "headword": "cane", "lang": "it", "translation": {"en": {"h": {"text": "a dog", "at": 1}}}})
    review(Path(glossreview.STORE).parent, "text", "animals/abc123")
    p = waiting(Path(ytpages.VIDEOS).parents[1], B)
    drafts.put("markdown:one", {"text": "ciao"})
    r = d.get("/settings/api/backups/everything")
    with zipfile.ZipFile(io.BytesIO(r.body)) as z:
        man = json.loads(z.read("parseh-everything.json"))
    zips = {"dictionary.zip", "reviews.zip", "transcripts.zip", "drafts.zip"}
    t.ok(zips <= set(man["more"]) and not zips & set(man["files"]), "they are in it, where an older Parseh does not refuse them", man["more"])
    t.ok({"config/peers.json", "config/sync/", "dict/", "corpus/"} <= {x["name"] for x in man["left_out"]}, "it says itself what is not in it")
    import appsettings
    at_ = t.tmp / "b.zip"
    at_.write_bytes(r.body)
    t.has(appsettings.identify(str(at_))["holds"], "the drafts", "the app names them before it loads them")
    home = Path(glossreview.STORE) / glossreview.name_of("text", "animals/abc123") / "state.json"
    for x in (kept, home, p):
        x.unlink()
    import shutil
    shutil.rmtree(home.parent)
    drafts.drop("markdown:one")
    got = d.ask("POST", "/settings/api/backups/everything/load", r.body, {"Content-Type": "application/zip"})
    t.eq(got.status, 201, "it is loaded: %s" % got.text[:300])
    back = {x["part"]: (x["restored"], x.get("error")) for x in got.json["parts"]}
    t.eq({k: back.get(k) for k in otherstores.PARTS}, {"dictionary": (["cane"], None), "reviews": (["abc123 (text)"], None),
                                                       "transcripts": (["dQw4w9WgXcQ"], None), "drafts": (["markdown:one"], None)}, "each says what it put back")
    t.ok(kept.is_file() and home.is_file() and p.is_file() and drafts.get("markdown:one"), "and each is there")
