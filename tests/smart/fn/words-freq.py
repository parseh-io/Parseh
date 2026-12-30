# SPDX-License-Identifier: GPL-3.0-or-later
"""A LANGUAGE'S FREQUENCY LIST (lib/getfreq.py): the size said before, the words kept in order and the counts left out (the one
format lib/wordpack.py reads), a file that is not the one measured refused with nothing installed, Stop, removal; the reading
help's kind and its credit on /licences/; the pair's pack behind a list installed, fetched again or removed after it
(lib/wordjobs.py); and a pair with few sentences, whose pack gets its list and its dictionary first."""
import corpus
import download
from fn import test
import getfreq
import hashlib
import json
import languages
import os
import re
import scene
import sqlite3
from unittest import mock
import web
import wordjobs
import wordpack
import words_fixture as F

W = scene.LOADED["words-rules"]
Case, on = W.Case, W.on

HERE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))

LIST = "che 3000\nnon 2500\ntom 9\nè 2000\nnot a line\ncasa 120\nmettere su 7\n\n"


class StandIn(Case):
    """A local stand-in of the lists' source, holding an Italian list, which getfreq is pointed at."""

    def setUp(self):
        for mod in (wordpack, corpus):
            old = mod.CORPUS_DIR
            mod.CORPUS_DIR = os.path.join(self.tmp, "corpus")
            self.after(setattr, mod, "CORPUS_DIR", old)
        self.body = LIST.encode("utf-8")
        old_files = dict(getfreq.FILES)
        self.after(setattr, getfreq, "FILES", old_files)
        self.network(freq=True)
        getfreq.FILES = dict(old_files, it=("it/it_50k.txt", len(self.body), hashlib.sha256(self.body).hexdigest(),
                                            5, 30))


    def network(self, freq=True, kaikki=False):
        """What the network answers: the lists' source, and kaikki's dictionary (a pair with few sentences asks it first)."""
        web.answers((re.escape(getfreq.BASE + "it/it_50k.txt"), (lambda url, data: self.body) if freq else web.REFUSED),
                    (r"^https://kaikki\.org/.*Italian", "".join(json.dumps(r) + "\n" for r in KAIKKI_IT).encode() if kaikki else web.REFUSED))


class Getter(StandIn):
    pass


@test("frequency list: every language parseh teaches has a list")
@on(Getter)
def _(t, me):
    me.look.eq(set(getfreq.languages_with()), set(languages.LANGS))
    me.look.eq(getfreq.FILES["zh"][0], "zh_cn/zh_cn_50k.txt")
    me.look.eq(bool(getfreq.has_list("ar.egy")), False)               # a dialect: no list of its own
    me.look.eq(getfreq.about("ar.egy"), {"have": False, "available": False})


@test("frequency list: the size is said before and the words are kept in order")
@on(Getter)
def _(t, me):
    p = getfreq.plan("it")
    me.look.eq((p["download"], p["measured"], p["have"]), (len(me.body), True, 0))
    heard = []
    out = getfreq.build("it", say=lambda *_: None, progress=lambda d, t, ph: heard.append((d, t, ph)))
    me.look.eq(out, os.path.join(me.tmp, "corpus", "it.freq.txt"))
    with open(out, encoding="utf-8") as fh:
        me.look.eq(fh.read(), "che\nnon\ntom\nè\ncasa\nmettere su\n")
    me.look.ok(heard and heard[-1][0] == heard[-1][1])
    a = getfreq.about("it")
    me.look.eq((a["have"], a["words"], a["licence"]), (True, 6, "CC BY-SA 4.0"))
    me.look.eq(bool(os.path.exists(os.path.join(me.tmp, "corpus", "it.freq.download"))), False)
    me.look.ok(getfreq.remove("it"))
    me.look.eq(bool(getfreq.installed("it")), False)
    # what stays is the mark that the person removed it (a thin pair's build does not fetch it again)
    me.look.eq(os.listdir(os.path.join(me.tmp, "corpus")), ["it.freq.declined"])


@test("frequency list: a file that changed at its source is refused and nothing is installed")
@on(Getter)
def _(t, me):
    f = getfreq.FILES["it"]
    getfreq.FILES["it"] = (f[0], f[1], "0" * 64, f[3], f[4])
    with me.look.raises(SystemExit) as e:
        getfreq.build("it", say=lambda *_: None)
    me.look.has("changed at its source", str(e.exception))
    me.look.eq(bool(getfreq.installed("it")), False)


@test("frequency list: stop keeps nothing installed")
@on(Getter)
def _(t, me):
    with me.look.raises(download.Cancelled):
        getfreq.build("it", say=lambda *_: None, cancel=lambda: True)
    me.look.eq(bool(getfreq.installed("it")), False)


@test("frequency list: a language with no list is refused")
@on(Getter)
def _(t, me):
    del getfreq.FILES["ca"]
    with me.look.raises(SystemExit):
        getfreq.build("ca", say=lambda *_: None)
    me.look.eq(getfreq.about("ca")["available"], False)


class Wired(Case):
    pass


@test("frequency list: the reading help and the licences know it")
@on(Wired)
def _(t, me):
    import lookuppage
    import notices
    me.look.eq(lookuppage.MODULES["freq"], "getfreq")
    me.look.has("freq:it", lookuppage.sizes())
    who, lic = notices.credits()["freq"]
    me.look.has("FrequencyWords", who)
    me.look.has("CC BY-SA 4.0", lic)
    me.look.has("Words: frequency lists", notices.fetched())


@test("frequency list: the routes are gated as the reading help's others")
@on(Wired)
def _(t, me):
    with open(os.path.join(HERE, "lib", "settingspage.py"), encoding="utf-8") as fh:
        src = fh.read()
    for route, setting in (("getfreq", "reading.get"), ("dropfreq", "reading.remove")):
        me.look.has('"/lookup/api/%s": ("%s",)' % (route, setting), src)


class Stale(Case):
    """The pack ranks by the list: one installed, fetched again or removed after it puts the pack behind."""

    def setUp(self):
        import lookup
        for mod, name, value in ((wordpack, "CORPUS_DIR", os.path.join(self.tmp, "corpus")),
                                 (corpus, "CORPUS_DIR", os.path.join(self.tmp, "corpus")),
                                 (lookup, "DICT_DIR", os.path.join(self.tmp, "dict"))):
            old = getattr(mod, name)
            setattr(mod, name, value)
            self.after(setattr, mod, name, old)

    def pack(self, has):
        c = F.italian(wordpack.path_for("it", "en"))
        c.execute("INSERT OR REPLACE INTO meta VALUES ('has', ?)", (json.dumps(has, sort_keys=True),))
        c.commit()
        c.close()
        st = os.stat(wordpack.path_for("it", "en"))
        os.utime(wordpack.path_for("it", "en"), (st.st_atime + 60, st.st_mtime + 60))

    def freq(self, later=0):
        p = os.path.join(self.tmp, "corpus", "it.freq.txt")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write("che\nnon\n")
        if later:
            t = os.path.getmtime(wordpack.path_for("it", "en")) + later
            os.utime(p, (t, t))
        return p


@test("frequency list: installed after")
@on(Stale)
def _(t, me):
    me.pack({"frequency_list": False})
    me.look.eq(wordjobs.wordpack_stale("it", "en"), "")
    me.freq()
    me.look.eq(wordjobs.wordpack_stale("it", "en"), "a frequency list was installed after the pack was built")
    me.look.eq(wordjobs.pack_state("it", "en")["state"], "behind")


@test("frequency list: fetched again after and removed after")
@on(Stale)
def _(t, me):
    p = me.freq()
    me.pack({"frequency_list": True})
    me.look.eq(wordjobs.wordpack_stale("it", "en"), "")
    me.freq(later=30)
    me.look.eq(wordjobs.wordpack_stale("it", "en"), "the frequency list was fetched again after the pack was built")
    os.unlink(p)
    me.look.eq(wordjobs.wordpack_stale("it", "en"), "the frequency list was removed after the pack was built")


@test("frequency list: a cefr list puts no pack behind")
@on(Stale)
def _(t, me):
    import wordlevels
    me.pack({})
    wordlevels.import_list("it", "\n".join("w%d\tA1" % i for i in range(30)), "x", "en")
    me.look.eq(wordjobs.wordpack_stale("it", "en"), "")


@test("frequency list: a device never calls the pack it fetched behind its own list or sentences")
@on(Stale)
def _(t, me):
    # The brief after the second evaluation, 6.1/6.2: a pack is assembled on a computer only.  A device's pack
    # came from a computer (wordjobs.install), and what the device fetches afterwards for its reading help -- the
    # frequency list, the sentences again, a dictionary -- never makes it "behind": only a newer pack its
    # computer offered at the last sync does, and the action is the sync, never a build.
    import time
    import corpus as corpus_mod
    import lookup
    import syncpacks
    import synclog
    for p in (mock.patch.object(syncpacks, "is_device", lambda: True),
              mock.patch.object(synclog, "HOME", os.path.join(me.tmp, "sync"))):
        p.start()
        me.after(p.stop)
    made = os.path.join(me.tmp, "from-the-computer.db")          # built there, with no list
    c = F.italian(made)
    c.execute("INSERT OR REPLACE INTO meta VALUES ('has', ?)", (json.dumps({"frequency_list": False}),))
    c.commit()
    c.close()
    wordjobs.install(made, "it", "en", built_on="the office", built_by="office-id", made_at=time.time() - 600)
    # then the device gets, for its reading help: the list, its sentences, a dictionary -- all after the pack
    me.freq(later=120)
    later = os.path.getmtime(wordpack.path_for("it", "en")) + 120
    cdb = corpus_mod.create(corpus_mod.path_for("it", "en"))
    cdb.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('built', '2099-01-01')")
    cdb.commit()
    cdb.close()
    d = lookup.create(lookup.path_for("it"))
    d.execute("INSERT INTO meta VALUES ('built', '2099-01-01')")
    d.commit()
    d.close()
    for p in (corpus_mod.path_for("it", "en"), lookup.path_for("it")):
        os.utime(p, (later, later))
    st = wordjobs.pack_state("it", "en")
    me.look.eq((st["state"], st["why"], st["action"], st["fetched_from"]), ("current", "", "", "the office"), st)
    me.look.eq(wordjobs.wordpack_stale("it", "en"), "")
    # on a computer the same pack, fetched from another computer, follows the computer that made it (a0.8.2):
    # not behind either; but the same holdings put a pack BUILT there behind -- they are really there
    with mock.patch.object(syncpacks, "is_device", lambda: False):
        me.look.eq(wordjobs.pack_state("it", "en")["state"], "current")
        real_meta = wordjobs._meta
        with mock.patch.object(wordjobs, "_meta", lambda p: {k: v for k, v in (real_meta(p) or {}).items()
                                                           if k not in ("fetched_from", "fetched_from_id")}):
            me.look.eq(wordjobs.pack_state("it", "en")["state"], "behind")
    # and on the device the one thing that does: its computer offered a newer pack at the last sync
    os.makedirs(synclog.HOME, exist_ok=True)
    with open(os.path.join(synclog.HOME, syncpacks.HEARD), "w", encoding="utf-8") as fh:
        json.dump({"heard": {"office-id": {"at": time.time(), "packs": {"it-en": {
            "lang": "it", "gloss": "en", "format": str(wordpack.PACK_FORMAT), "made_at": time.time(),
            "size": 1, "sha": "0" * 64}}}}, "held": {}}, fh)
    st = wordjobs.pack_state("it", "en")
    me.look.eq((st["state"], st["action"]), ("behind", "sync"), st)
    me.look.has("the office has a newer one", st["why"])


# ---------------------------------------------------------------- A3: a thin pair gets its list by default

THIN_ROWS = [("Parola%d che non è casa." % i, "Word %d that is not home." % i) for i in range(80)]
# a thick corpus: no df shared by TIE words (word k is in k sentences, the first 60 words)
THICK_DF = [("w%d" % k, k) for k in range(1, 61)]


class FakeTask:
    """lib/tasks.py's handle as _build_work uses it: a call sets the line and the bar."""

    def __init__(self, stop=False):
        self.record, self.lines, self.stop = {}, [], stop

    def __call__(self, line, done=None, total=None):
        self.record["line"] = line
        self.lines.append(line)

    def cancelled(self):
        return self.stop


class ThinBase(StandIn):
    """A thin pair's tree: the list's stand-in, the dictionary's, a thin or a thick corpus."""

    def setUp(self):
        super().setUp()
        import test_wordpack
        tree = os.path.join(self.tmp, "tree")
        for d in ("dict", "arasaac", "mt", "books", "videos"):
            os.makedirs(os.path.join(tree, d))
        import books
        import getarasaac
        import getsyn
        import lookup
        import ytpages
        for mod, attr, d in ((lookup, "DICT_DIR", "dict"), (getarasaac, "ARASAAC_DIR", "arasaac"),
                             (getsyn, "MT_DIR", "mt"), (books, "BOOKS_DIR", "books"), (ytpages, "VIDEOS", "videos")):
            pt = mock.patch.object(mod, attr, os.path.join(tree, d))
            pt.start()
            self.after(pt.stop)
        self.make_corpus = test_wordpack.make_corpus
        # the stand-in's list holds the fixture's words too, as a real list holds a real corpus's (wordpack
        # FREQ_COVER): "che" first, then the rest
        self.body = (LIST + "".join("parola%d %d\n" % (i, 100 - i) for i in range(80))).encode("utf-8")
        getfreq.FILES["it"] = ("it/it_50k.txt", len(self.body), hashlib.sha256(self.body).hexdigest(), 86, 600)
        getattr(getfreq, "_THIN", {}).clear()

    def thin_corpus(self):
        self.make_corpus(corpus.path_for("it", "en"), "it", THIN_ROWS)

    def thick_corpus(self):
        c = corpus.create(corpus.path_for("it", "en"))
        c.executemany("INSERT INTO df (word, n) VALUES (?,?)", THICK_DF)
        c.commit()
        c.close()


class ThinPair(ThinBase):
    """A3 (the owner, 2026-12-03): a pair whose sentences tie its ranks gets the frequency list as part of its
    pack's build, with its size said before, offline-safe, cancellable, credited, and not again once removed."""

    def setUp(self):
        super().setUp()
        # the dictionary a thin pair's build also gets first is ThinDictionary's: here the build has one already
        # in the sense that matters, it asks for none (the list's own behaviour is what is tested)
        import wordspage
        pt = mock.patch.object(wordspage, "fetch_dict_for_pack", lambda *a, **k: "")
        pt.start()
        self.after(pt.stop)


@test("frequency list: thin is measured by the ties of the first ranks")
@on(ThinPair)
def _(t, me):
    me.look.eq(getfreq.tied_share("it", "en"), None)          # no corpus: nothing to say
    me.thin_corpus()
    me.look.ok(getfreq.tied_share("it", "en") >= getfreq.THIN_SHARE)
    me.look.ok(getfreq.thin("it", "en"))
    pp = getfreq.pack_plan("it", "en")
    me.look.eq((pp["freq"], pp["why"], pp["plan"]["download"]), (True, "thin", len(me.body)))
    os.unlink(corpus.path_for("it", "en"))
    me.thick_corpus()
    me.look.eq(getfreq.tied_share("it", "en"), 0.0)
    me.look.eq(getfreq.pack_plan("it", "en")["why"], "not thin")


@test("frequency list: a thin pair's build gets the list first and says so")
@on(ThinPair)
def _(t, me):
    import wordspage
    me.thin_corpus()
    t = FakeTask()
    res = wordspage._build_work(t, "it", "en")
    me.look.ok(getfreq.installed("it"))
    me.look.eq(getfreq.about("it")["by"], "pack")
    me.look.has("frequency list", res["note"])
    me.look.ok(any("Getting the frequency list" in x for x in t.lines))
    # ONE WORD FOR ONE THING (the a0.8.0 test review, lane R4's leftover): the line the build's progress shows for a
    # thin pair never says "few", the word of the pair's page's line for a pair under the three-sentence line
    said = [x for x in t.lines if "Getting the frequency list" in x][0]
    me.look.ok(not re.search(r"(?i)\bfew\b", said))
    me.look.has("its sentences cannot tell common words from rare ones", said)
    c = wordpack.open("it", "en")
    me.after(c.close)
    has = json.loads(c.execute("SELECT value FROM meta WHERE key = 'has'").fetchone()[0])
    me.look.ok(has["frequency_list"])
    # ranked by it: the list's first word is rank 1, though every sentence holds "che", "non" and "casa"
    me.look.eq(c.execute("SELECT key FROM word WHERE rank = 1").fetchone()[0], "che")
    me.look.ok(any("CC BY-SA 4.0" in h for h in wordspage.helps(has, "it")))
    # the pack is not behind the list it was built with
    me.look.eq(wordjobs.wordpack_stale("it", "en"), "")
    me.look.eq(getfreq.pack_plan("it", "en")["why"], "here")


@test("frequency list: with no network the pack is built by its sentences and says why")
@on(ThinPair)
def _(t, me):
    import wordspage
    me.thin_corpus()
    me.network(freq=False)
    res = wordspage._build_work(FakeTask(), "it", "en")
    me.look.eq(bool(getfreq.installed("it")), False)
    me.look.has("ranked by its sentences", res["line"])
    # the reason kept apart, said once by the pair's page in the line of what the next build gets first (the UI
    # review's finding 14), never again in the note
    me.look.eq(res["missing"], {"freq": "no network answered"})
    me.look.lacks("could not", res.get("note", ""))
    c = wordpack.open("it", "en")
    me.after(c.close)
    me.look.eq(bool(json.loads(c.execute("SELECT value FROM meta WHERE key = 'has'").fetchone()[0])
                     ["frequency_list"]), False)


@test("frequency list: stop while fetching stops the build")
@on(ThinPair)
def _(t, me):
    import wordspage
    me.thin_corpus()
    t = FakeTask(stop=True)
    with me.look.raises(download.Cancelled):
        wordspage._build_work(t, "it", "en")
    me.look.ok(t.lines and "Getting the frequency list" in t.lines[-1])   # stopped in the list's download
    me.look.eq(bool(getfreq.installed("it")), False)
    me.look.eq(bool(os.path.exists(wordpack.path_for("it", "en"))), False)


@test("frequency list: removed by the person it is not fetched again")
@on(ThinPair)
def _(t, me):
    import wordspage
    me.thin_corpus()
    getfreq.build("it", say=lambda *_: None)
    getfreq.remove("it")
    me.look.eq(getfreq.pack_plan("it", "en")["why"], "removed")
    t = FakeTask()
    res = wordspage._build_work(t, "it", "en")
    me.look.eq(bool(getfreq.installed("it")), False)
    me.look.lacks("note", res)
    # their own Get takes the mark away
    getfreq.build("it", say=lambda *_: None)
    me.look.eq(bool(getfreq.declined("it")), False)


@test("frequency list: a build resumed after a restart waits for wifi before the list")
@on(ThinPair)
def _(t, me):
    import metered
    import wordspage
    me.thin_corpus()
    with mock.patch.object(metered, "hold") as hold:
        wordspage._build_work(FakeTask(), "it", "en")
        hold.assert_not_called()                                    # pressed: never held back
        getfreq.remove("it")
        os.unlink(getfreq.declined_for("it"))
        wordspage._build_work(FakeTask(), "it", "en", resumed=True)
        me.look.eq(hold.call_args[0][1], len(me.body))


@test("frequency list: a list cut into other words is read and left unused")
@on(ThinPair)
def _(t, me):
    # Japanese's subtitles list is cut into kanji and kana pieces: ranked by it, the first levels emptied
    import wordspage
    me.thin_corpus()
    os.makedirs(corpus.CORPUS_DIR, exist_ok=True)
    with open(getfreq.path_for("it"), "w", encoding="utf-8") as fh:
        fh.write("".join("pezzo%d\n" % i for i in range(40)) + "casa\n")
    wordpack.build("it", "en", say=lambda *_: None)
    c = wordpack.open("it", "en")
    me.after(c.close)
    has = json.loads(c.execute("SELECT value FROM meta WHERE key = 'has'").fetchone()[0])
    me.look.eq(bool(has["frequency_list"]), False)
    me.look.ok(has["frequency_list_cover"] < wordpack.FREQ_COVER)
    me.look.eq(wordjobs.wordpack_stale("it", "en"), "")         # not behind: building again changes nothing
    me.look.ok(wordspage.pack_state("it", "en")["list_cover"] is not None)
    me.look.eq(getfreq.pack_plan("ja", "en")["why"], "cut apart")


@test("frequency list: the pair page says the size before")
@on(ThinPair)
def _(t, me):
    # what the pair's page is given (wordspage.state, the one answer it draws from): the list and its size,
    # before anything is fetched
    import wordspage
    import wordstore
    pt = mock.patch.object(wordstore, "WORDS_DIR", os.path.join(me.tmp, "words"))
    pt.start()
    me.after(pt.stop)
    me.thin_corpus()
    pp = wordspage.state("it", "en")["pack_plan"]
    me.look.eq((pp["freq"], pp["why"], pp["plan"]["download"]), (True, "thin", len(me.body)))
    t.eq(bool(getfreq.installed("it")), False, "said before: nothing fetched to say it")
    # the page draws it from there (driving the drawn line is tests/smart/page/words.mjs's)
    with open(os.path.join(HERE, "lib", "words.js"), encoding="utf-8") as fh:
        js = fh.read()
    me.look.has("data-wd-build-freq", js)
    me.look.has("data-wd-build-note", js)


KAIKKI_IT = [{"word": "casa", "pos": "noun", "lang_code": "it", "senses": [
    {"glosses": ["house, home"], "examples": [{"text": "La casa è grande.", "english": "The house is big."}]}]},
             {"word": "non", "pos": "adv", "lang_code": "it", "senses": [{"glosses": ["not"]}]}]


class ThinDictionary(ThinBase):
    """7.4 of the Words improvements brief: a thin pair's build gets a missing dictionary first, its size said on
    the pair's page before; a dictionary without examples is offered to be fetched again.  kaikki is a
    stand-in."""

    def setUp(self):
        super().setUp()
        self.network(kaikki=True)


@test("frequency list: a thin pair's build gets a missing dictionary first and says so")
@on(ThinDictionary)
def _(t, me):
    import getdict
    import lookup
    import wordspage
    me.thin_corpus()
    dp = wordspage.dict_plan("it", "en")
    me.look.eq((dp["have"], dp["fetch"], dp["why"]), (False, True, "thin"))
    me.look.eq(dp["plan"]["download"], getdict.MEASURED["it"][0])      # said before: no request
    t = FakeTask()
    res = wordspage._build_work(t, "it", "en")
    me.look.ok(os.path.isfile(lookup.path_for("it")))
    me.look.ok(any("Getting the dictionary for Italian" in x for x in t.lines))
    me.look.has("The dictionary for Italian came with it", res["note"])
    c = wordpack.open("it", "en")
    me.after(c.close)
    me.look.eq(c.execute("SELECT gloss FROM word WHERE key = 'casa'").fetchone()[0], "house, home")
    me.look.eq(bool(wordspage.dict_plan("it", "en")["fetch"]), False)


@test("frequency list: a dictionary refused leaves the list and the build as they were")
@on(ThinDictionary)
def _(t, me):
    import getdict
    import wordspage
    me.network(kaikki=False)
    me.thin_corpus()
    res = wordspage._build_work(FakeTask(), "it", "en")
    me.look.ok(getfreq.installed("it"))
    me.look.has("without a dictionary", res["line"])
    me.look.eq(res["missing"], {"dict": "no network answered"})
    me.look.lacks("could not", res["note"])
    me.look.has("frequency list", res["note"])
    me.look.ok(os.path.isfile(wordpack.path_for("it", "en")))


@test("frequency list: a thick pair does not fetch it")
@on(ThinDictionary)
def _(t, me):
    import wordspage
    me.thick_corpus()
    dp = wordspage.dict_plan("it", "en")
    me.look.eq((dp["fetch"], dp["why"], dp["plan"]), (False, "not thin", None))


@test("frequency list: a dictionary without examples is offered again with its size")
@on(ThinDictionary)
def _(t, me):
    import getdict
    import lookup
    import sqlite3
    import wordspage
    me.thick_corpus()
    getdict.build("it", say=lambda *_: None)
    me.look.eq(wordspage.dict_plan("it", "en")["again"], False)            # it has examples
    c = sqlite3.connect(lookup.path_for("it"))
    c.execute("DROP TABLE example")
    c.commit()
    c.close()
    dp = wordspage.dict_plan("it", "en")
    me.look.eq((dp["have"], dp["examples"], dp["again"], dp["why"]), (True, False, True, "no examples"))
    me.look.eq(dp["plan"]["download"], getdict.MEASURED["it"][0])
    me.look.ok(wordspage.state("it", "en")["dict_plan"]["again"])
    with open(os.path.join(HERE, "lib", "words.js"), encoding="utf-8") as fh:
        js = fh.read()
    for mark in ("data-wd-build-dict", "data-wd-dict-get", "/lookup/api/getdict", "Fetch the dictionary again"):
        me.look.has(mark, js)
