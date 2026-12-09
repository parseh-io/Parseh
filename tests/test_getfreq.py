# SPDX-License-Identifier: GPL-3.0-or-later
"""A language's frequency list (lib/getfreq.py, a0.8.0 lane I), fetched from a local stand-in of its source (no
network): the size said before, the words kept in order and the counts left out (the one format lib/wordpack.py
reads), a file that is not the one measured refused with nothing installed, Stop keeping what came, removal; the
reading help's kind, its credit on /licences/; and the pair's pack said to be behind a list installed, fetched
again or removed after it (lib/wordjobs.py)."""
import hashlib
import http.server
import json
import sqlite3
import os
import shutil
import sys
import tempfile
import threading
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
sys.path.insert(0, HERE)
import corpus                                                  # noqa: E402
import download                                                # noqa: E402
import getfreq                                                 # noqa: E402
import languages                                               # noqa: E402
import wordjobs                                                # noqa: E402
import wordpack                                                # noqa: E402
import words_fixture as F                                      # noqa: E402

LIST = "che 3000\nnon 2500\ntom 9\nè 2000\nnot a line\ncasa 120\nmettere su 7\n\n"


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class StandIn(unittest.TestCase):
    """A local stand-in of the lists' source, holding an Italian list, which getfreq is pointed at."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="getfreq-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for mod in (wordpack, corpus):
            old = mod.CORPUS_DIR
            mod.CORPUS_DIR = os.path.join(self.tmp, "corpus")
            self.addCleanup(setattr, mod, "CORPUS_DIR", old)
        src = os.path.join(self.tmp, "src", "it")
        os.makedirs(src)
        self.body = LIST.encode("utf-8")
        with open(os.path.join(src, "it_50k.txt"), "wb") as fh:
            fh.write(self.body)
        root = os.path.join(self.tmp, "src")
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), lambda *a: Quiet(*a, directory=root))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        old_base, old_files = getfreq.BASE, dict(getfreq.FILES)
        self.addCleanup(setattr, getfreq, "BASE", old_base)
        self.addCleanup(setattr, getfreq, "FILES", old_files)
        getfreq.BASE = "http://127.0.0.1:%d/" % srv.server_address[1]
        getfreq.FILES = dict(old_files, it=("it/it_50k.txt", len(self.body), hashlib.sha256(self.body).hexdigest(),
                                            5, 30))


class Getter(StandIn):
    def test_every_language_parseh_teaches_has_a_list(self):
        self.assertEqual(set(getfreq.languages_with()), set(languages.LANGS))
        self.assertEqual(getfreq.FILES["zh"][0], "zh_cn/zh_cn_50k.txt")
        self.assertFalse(getfreq.has_list("ar.egy"))               # a dialect: no list of its own
        self.assertEqual(getfreq.about("ar.egy"), {"have": False, "available": False})

    def test_the_size_is_said_before_and_the_words_are_kept_in_order(self):
        p = getfreq.plan("it")
        self.assertEqual((p["download"], p["measured"], p["have"]), (len(self.body), True, 0))
        heard = []
        out = getfreq.build("it", say=lambda *_: None, progress=lambda d, t, ph: heard.append((d, t, ph)))
        self.assertEqual(out, os.path.join(self.tmp, "corpus", "it.freq.txt"))
        with open(out, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "che\nnon\ntom\nè\ncasa\nmettere su\n")
        self.assertTrue(heard and heard[-1][0] == heard[-1][1])
        a = getfreq.about("it")
        self.assertEqual((a["have"], a["words"], a["licence"]), (True, 6, "CC BY-SA 4.0"))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "corpus", "it.freq.download")))
        self.assertTrue(getfreq.remove("it"))
        self.assertFalse(getfreq.installed("it"))
        # what stays is the mark that the person removed it (a thin pair's build does not fetch it again)
        self.assertEqual(os.listdir(os.path.join(self.tmp, "corpus")), ["it.freq.declined"])

    def test_a_file_that_changed_at_its_source_is_refused_and_nothing_is_installed(self):
        f = getfreq.FILES["it"]
        getfreq.FILES["it"] = (f[0], f[1], "0" * 64, f[3], f[4])
        with self.assertRaises(SystemExit) as e:
            getfreq.build("it", say=lambda *_: None)
        self.assertIn("changed at its source", str(e.exception))
        self.assertFalse(getfreq.installed("it"))

    def test_stop_keeps_nothing_installed(self):
        with self.assertRaises(download.Cancelled):
            getfreq.build("it", say=lambda *_: None, cancel=lambda: True)
        self.assertFalse(getfreq.installed("it"))

    def test_a_language_with_no_list_is_refused(self):
        del getfreq.FILES["ca"]
        with self.assertRaises(SystemExit):
            getfreq.build("ca", say=lambda *_: None)
        self.assertEqual(getfreq.about("ca")["available"], False)


class Wired(unittest.TestCase):
    def test_the_reading_help_and_the_licences_know_it(self):
        import lookuppage
        import notices
        self.assertEqual(lookuppage.MODULES["freq"], "getfreq")
        self.assertIn("freq:it", lookuppage.sizes())
        who, lic = notices.credits()["freq"]
        self.assertIn("FrequencyWords", who)
        self.assertIn("CC BY-SA 4.0", lic)
        self.assertIn("Words: frequency lists", notices.fetched())

    def test_the_routes_are_gated_as_the_reading_helps_others(self):
        with open(os.path.join(HERE, "..", "lib", "settingspage.py"), encoding="utf-8") as fh:
            src = fh.read()
        for route, setting in (("getfreq", "reading.get"), ("dropfreq", "reading.remove")):
            self.assertIn('"/lookup/api/%s": ("%s",)' % (route, setting), src)


class Stale(unittest.TestCase):
    """The pack ranks by the list: one installed, fetched again or removed after it puts the pack behind."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="getfreq-stale-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        import lookup
        for mod, name, value in ((wordpack, "CORPUS_DIR", os.path.join(self.tmp, "corpus")),
                                 (corpus, "CORPUS_DIR", os.path.join(self.tmp, "corpus")),
                                 (lookup, "DICT_DIR", os.path.join(self.tmp, "dict"))):
            old = getattr(mod, name)
            setattr(mod, name, value)
            self.addCleanup(setattr, mod, name, old)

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

    def test_installed_after(self):
        self.pack({"frequency_list": False})
        self.assertEqual(wordjobs.wordpack_stale("it", "en"), "")
        self.freq()
        self.assertEqual(wordjobs.wordpack_stale("it", "en"), "a frequency list was installed after the pack was built")
        self.assertEqual(wordjobs.pack_state("it", "en")["state"], "behind")

    def test_fetched_again_after_and_removed_after(self):
        p = self.freq()
        self.pack({"frequency_list": True})
        self.assertEqual(wordjobs.wordpack_stale("it", "en"), "")
        self.freq(later=30)
        self.assertEqual(wordjobs.wordpack_stale("it", "en"), "the frequency list was fetched again after the pack was built")
        os.unlink(p)
        self.assertEqual(wordjobs.wordpack_stale("it", "en"), "the frequency list was removed after the pack was built")

    def test_a_cefr_list_puts_no_pack_behind(self):
        import wordlevels
        self.pack({})
        wordlevels.import_list("it", "\n".join("w%d\tA1" % i for i in range(30)), "x", "en")
        self.assertEqual(wordjobs.wordpack_stale("it", "en"), "")

    def test_a_device_never_calls_the_pack_it_fetched_behind_its_own_list_or_sentences(self):
        # The brief after the second evaluation, 6.1/6.2: a pack is assembled on a computer only.  A device's pack
        # came from a computer (wordjobs.install), and what the device fetches afterwards for its reading help -- the
        # frequency list, the sentences again, a dictionary -- never makes it "behind": only a newer pack its
        # computer offered at the last sync does, and the action is the sync, never a build.
        import time
        import corpus as corpus_mod
        import lookup
        import syncpacks
        import synclog
        from unittest import mock
        for p in (mock.patch.object(syncpacks, "is_device", lambda: True),
                  mock.patch.object(synclog, "HOME", os.path.join(self.tmp, "sync"))):
            p.start()
            self.addCleanup(p.stop)
        made = os.path.join(self.tmp, "from-the-computer.db")          # built there, with no list
        c = F.italian(made)
        c.execute("INSERT OR REPLACE INTO meta VALUES ('has', ?)", (json.dumps({"frequency_list": False}),))
        c.commit()
        c.close()
        wordjobs.install(made, "it", "en", built_on="the office", built_by="office-id", made_at=time.time() - 600)
        # then the device gets, for its reading help: the list, its sentences, a dictionary -- all after the pack
        self.freq(later=120)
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
        self.assertEqual((st["state"], st["why"], st["action"], st["fetched_from"]),
                         ("current", "", "", "the office"), st)
        self.assertEqual(wordjobs.wordpack_stale("it", "en"), "")
        # on a computer the same pack, fetched from another computer, follows the computer that made it (a0.8.2):
        # not behind either; but the same holdings put a pack BUILT there behind -- they are really there
        with mock.patch.object(syncpacks, "is_device", lambda: False):
            self.assertEqual(wordjobs.pack_state("it", "en")["state"], "current")
            real_meta = wordjobs._meta
            with mock.patch.object(wordjobs, "_meta", lambda p: {k: v for k, v in (real_meta(p) or {}).items()
                                                               if k not in ("fetched_from", "fetched_from_id")}):
                self.assertEqual(wordjobs.pack_state("it", "en")["state"], "behind")
        # and on the device the one thing that does: its computer offered a newer pack at the last sync
        os.makedirs(synclog.HOME, exist_ok=True)
        with open(os.path.join(synclog.HOME, syncpacks.HEARD), "w", encoding="utf-8") as fh:
            json.dump({"heard": {"office-id": {"at": time.time(), "packs": {"it-en": {
                "lang": "it", "gloss": "en", "format": str(wordpack.PACK_FORMAT), "made_at": time.time(),
                "size": 1, "sha": "0" * 64}}}}, "held": {}}, fh)
        st = wordjobs.pack_state("it", "en")
        self.assertEqual((st["state"], st["action"]), ("behind", "sync"), st)
        self.assertIn("the office has a newer one", st["why"])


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
    """A thin pair's tree: the list's stand-in, the dictionary's (kaikki_url), a thin or a thick corpus."""

    def setUp(self):
        super().setUp()
        import test_wordpack
        from unittest import mock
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
            self.addCleanup(pt.stop)
        self.make_corpus = test_wordpack.make_corpus
        # the stand-in's list holds the fixture's words too, as a real list holds a real corpus's (wordpack
        # FREQ_COVER): "che" first, then the rest
        self.body = (LIST + "".join("parola%d %d\n" % (i, 100 - i) for i in range(80))).encode("utf-8")
        with open(os.path.join(self.tmp, "src", "it", "it_50k.txt"), "wb") as fh:
            fh.write(self.body)
        getfreq.FILES["it"] = ("it/it_50k.txt", len(self.body), hashlib.sha256(self.body).hexdigest(), 86, 600)
        getattr(getfreq, "_THIN", {}).clear()
        # a thin pair with no dictionary also gets the dictionary first (wordspage.fetch_dict_for_pack): kaikki is
        # never asked here; ThinDictionary below serves a stand-in of it
        import getdict
        old_url = getdict.URL
        self.addCleanup(setattr, getdict, "URL", old_url)
        getdict.URL = self.kaikki_url()

    def refused_port(self):
        """A port bound here and never listened on, held until the test ends: a connection is refused at once, and
        no other program can take the port meanwhile (a socket closed before use would leave that race)."""
        import socket
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        self.addCleanup(s.close)
        return s.getsockname()[1]

    def kaikki_url(self):
        return "http://127.0.0.1:%d/%%s/%%s.jsonl" % self.refused_port()    # nothing listens: refused at once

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
        from unittest import mock
        pt = mock.patch.object(wordspage, "fetch_dict_for_pack", lambda *a, **k: "")
        pt.start()
        self.addCleanup(pt.stop)

    def test_thin_is_measured_by_the_ties_of_the_first_ranks(self):
        self.assertIsNone(getfreq.tied_share("it", "en"))          # no corpus: nothing to say
        self.thin_corpus()
        self.assertGreaterEqual(getfreq.tied_share("it", "en"), getfreq.THIN_SHARE)
        self.assertTrue(getfreq.thin("it", "en"))
        pp = getfreq.pack_plan("it", "en")
        self.assertEqual((pp["freq"], pp["why"], pp["plan"]["download"]), (True, "thin", len(self.body)))
        os.unlink(corpus.path_for("it", "en"))
        self.thick_corpus()
        self.assertEqual(getfreq.tied_share("it", "en"), 0.0)
        self.assertEqual(getfreq.pack_plan("it", "en")["why"], "not thin")

    def test_a_thin_pairs_build_gets_the_list_first_and_says_so(self):
        import wordspage
        self.thin_corpus()
        t = FakeTask()
        res = wordspage._build_work(t, "it", "en")
        self.assertTrue(getfreq.installed("it"))
        self.assertEqual(getfreq.about("it")["by"], "pack")
        self.assertIn("frequency list", res["note"])
        self.assertTrue(any("Getting the frequency list" in x for x in t.lines))
        # ONE WORD FOR ONE THING (the a0.8.0 test review, lane R4's leftover): the line the build's progress shows for a
        # thin pair never says "few", the word of the pair's page's line for a pair under the three-sentence line
        said = [x for x in t.lines if "Getting the frequency list" in x][0]
        self.assertNotRegex(said, r"(?i)\bfew\b")
        self.assertIn("its sentences cannot tell common words from rare ones", said)
        c = wordpack.open("it", "en")
        self.addCleanup(c.close)
        has = json.loads(c.execute("SELECT value FROM meta WHERE key = 'has'").fetchone()[0])
        self.assertTrue(has["frequency_list"])
        # ranked by it: the list's first word is rank 1, though every sentence holds "che", "non" and "casa"
        self.assertEqual(c.execute("SELECT key FROM word WHERE rank = 1").fetchone()[0], "che")
        self.assertTrue(any("CC BY-SA 4.0" in h for h in wordspage.helps(has, "it")))
        # the pack is not behind the list it was built with
        self.assertEqual(wordjobs.wordpack_stale("it", "en"), "")
        self.assertEqual(getfreq.pack_plan("it", "en")["why"], "here")

    def test_offline_the_pack_is_built_by_its_sentences_and_says_why(self):
        import wordspage
        self.thin_corpus()
        getfreq.BASE = "http://127.0.0.1:%d/" % self.refused_port()        # nothing listens: refused at once
        res = wordspage._build_work(FakeTask(), "it", "en")
        self.assertFalse(getfreq.installed("it"))
        self.assertIn("ranked by its sentences", res["line"])
        # the reason kept apart, said once by the pair's page in the line of what the next build gets first (the UI
        # review's finding 14), never again in the note
        self.assertEqual(res["missing"], {"freq": "no network answered"})
        self.assertNotIn("could not", res.get("note", ""))
        c = wordpack.open("it", "en")
        self.addCleanup(c.close)
        self.assertFalse(json.loads(c.execute("SELECT value FROM meta WHERE key = 'has'").fetchone()[0])
                         ["frequency_list"])

    def test_stop_while_fetching_stops_the_build(self):
        import wordspage
        self.thin_corpus()
        t = FakeTask(stop=True)
        with self.assertRaises(download.Cancelled):
            wordspage._build_work(t, "it", "en")
        self.assertTrue(t.lines and "Getting the frequency list" in t.lines[-1])   # stopped in the list's download
        self.assertFalse(getfreq.installed("it"))
        self.assertFalse(os.path.exists(wordpack.path_for("it", "en")))

    def test_removed_by_the_person_it_is_not_fetched_again(self):
        import wordspage
        self.thin_corpus()
        getfreq.build("it", say=lambda *_: None)
        getfreq.remove("it")
        self.assertEqual(getfreq.pack_plan("it", "en")["why"], "removed")
        t = FakeTask()
        res = wordspage._build_work(t, "it", "en")
        self.assertFalse(getfreq.installed("it"))
        self.assertNotIn("note", res)
        # their own Get takes the mark away
        getfreq.build("it", say=lambda *_: None)
        self.assertFalse(getfreq.declined("it"))

    def test_a_build_resumed_after_a_restart_waits_for_wifi_before_the_list(self):
        import metered
        import wordspage
        from unittest import mock
        self.thin_corpus()
        with mock.patch.object(metered, "hold") as hold:
            wordspage._build_work(FakeTask(), "it", "en")
            hold.assert_not_called()                                    # pressed: never held back
            getfreq.remove("it")
            os.unlink(getfreq.declined_for("it"))
            wordspage._build_work(FakeTask(), "it", "en", resumed=True)
            self.assertEqual(hold.call_args[0][1], len(self.body))

    def test_a_list_cut_into_other_words_is_read_and_left_unused(self):
        # Japanese's subtitles list is cut into kanji and kana pieces: ranked by it, the first levels emptied
        import wordspage
        self.thin_corpus()
        os.makedirs(corpus.CORPUS_DIR, exist_ok=True)
        with open(getfreq.path_for("it"), "w", encoding="utf-8") as fh:
            fh.write("".join("pezzo%d\n" % i for i in range(40)) + "casa\n")
        wordpack.build("it", "en", say=lambda *_: None)
        c = wordpack.open("it", "en")
        self.addCleanup(c.close)
        has = json.loads(c.execute("SELECT value FROM meta WHERE key = 'has'").fetchone()[0])
        self.assertFalse(has["frequency_list"])
        self.assertLess(has["frequency_list_cover"], wordpack.FREQ_COVER)
        self.assertEqual(wordjobs.wordpack_stale("it", "en"), "")         # not behind: building again changes nothing
        self.assertIsNotNone(wordspage.pack_state("it", "en")["list_cover"])
        self.assertEqual(getfreq.pack_plan("ja", "en")["why"], "cut apart")     # so never fetched by default

    def test_the_pair_page_says_the_size_before(self):
        # what the pair's page is given (wordspage.state, the one answer it draws from): the list and its size,
        # before anything is fetched
        import wordspage
        import wordstore
        from unittest import mock
        pt = mock.patch.object(wordstore, "WORDS_DIR", os.path.join(self.tmp, "words"))
        pt.start()
        self.addCleanup(pt.stop)
        self.thin_corpus()
        pp = wordspage.state("it", "en")["pack_plan"]
        self.assertEqual((pp["freq"], pp["why"], pp["plan"]["download"]), (True, "thin", len(self.body)))
        self.assertFalse(getfreq.installed("it"), "said before: nothing fetched to say it")
        # the page draws it from there (driving the drawn line is the Words door's suite's, words_door.mjs)
        with open(os.path.join(HERE, "..", "lib", "words.js"), encoding="utf-8") as fh:
            js = fh.read()
        self.assertIn("data-wd-build-freq", js)
        self.assertIn("data-wd-build-note", js)



KAIKKI_IT = [{"word": "casa", "pos": "noun", "lang_code": "it", "senses": [
    {"glosses": ["house, home"], "examples": [{"text": "La casa è grande.", "english": "The house is big."}]}]},
             {"word": "non", "pos": "adv", "lang_code": "it", "senses": [{"glosses": ["not"]}]}]


class ThinDictionary(ThinBase):
    """7.4 of the Words improvements brief: a thin pair's build gets a missing dictionary first, its size said on
    the pair's page before; a dictionary without examples is offered to be fetched again.  kaikki's stand-in is
    local."""

    def kaikki_url(self):
        root = os.path.join(self.tmp, "kaikki")
        os.makedirs(os.path.join(root, "Italian"))
        with open(os.path.join(root, "Italian", "kaikki.org-dictionary-Italian.jsonl"), "w", encoding="utf-8") as fh:
            fh.write("".join(json.dumps(r) + "\n" for r in KAIKKI_IT))
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), lambda *a: Quiet(*a, directory=root))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        return "http://127.0.0.1:%d/%%s/kaikki.org-dictionary-%%s.jsonl" % srv.server_address[1]

    def test_a_thin_pairs_build_gets_a_missing_dictionary_first_and_says_so(self):
        import getdict
        import lookup
        import wordspage
        self.thin_corpus()
        dp = wordspage.dict_plan("it", "en")
        self.assertEqual((dp["have"], dp["fetch"], dp["why"]), (False, True, "thin"))
        self.assertEqual(dp["plan"]["download"], getdict.MEASURED["it"][0])      # said before: no request
        t = FakeTask()
        res = wordspage._build_work(t, "it", "en")
        self.assertTrue(os.path.isfile(lookup.path_for("it")))
        self.assertTrue(any("Getting the dictionary for Italian" in x for x in t.lines))
        self.assertIn("The dictionary for Italian came with it", res["note"])
        c = wordpack.open("it", "en")
        self.addCleanup(c.close)
        self.assertEqual(c.execute("SELECT gloss FROM word WHERE key = 'casa'").fetchone()[0], "house, home")
        self.assertFalse(wordspage.dict_plan("it", "en")["fetch"])                   # here now: not again

    def test_a_dictionary_refused_leaves_the_list_and_the_build_as_they_were(self):
        import getdict
        import wordspage
        getdict.URL = ThinBase.kaikki_url(self)                    # nothing listens
        self.thin_corpus()
        res = wordspage._build_work(FakeTask(), "it", "en")
        self.assertTrue(getfreq.installed("it"))
        self.assertIn("without a dictionary", res["line"])
        self.assertEqual(res["missing"], {"dict": "no network answered"})
        self.assertNotIn("could not", res["note"])
        self.assertIn("frequency list", res["note"])
        self.assertTrue(os.path.isfile(wordpack.path_for("it", "en")))

    def test_a_thick_pair_does_not_fetch_it(self):
        import wordspage
        self.thick_corpus()
        dp = wordspage.dict_plan("it", "en")
        self.assertEqual((dp["fetch"], dp["why"], dp["plan"]), (False, "not thin", None))

    def test_a_dictionary_without_examples_is_offered_again_with_its_size(self):
        import getdict
        import lookup
        import sqlite3
        import wordspage
        self.thick_corpus()
        getdict.build("it", say=lambda *_: None)
        self.assertEqual(wordspage.dict_plan("it", "en")["again"], False)            # it has examples
        c = sqlite3.connect(lookup.path_for("it"))
        c.execute("DROP TABLE example")
        c.commit()
        c.close()
        dp = wordspage.dict_plan("it", "en")
        self.assertEqual((dp["have"], dp["examples"], dp["again"], dp["why"]), (True, False, True, "no examples"))
        self.assertEqual(dp["plan"]["download"], getdict.MEASURED["it"][0])
        self.assertTrue(wordspage.state("it", "en")["dict_plan"]["again"])
        with open(os.path.join(HERE, "..", "lib", "words.js"), encoding="utf-8") as fh:
            js = fh.read()
        for mark in ("data-wd-build-dict", "data-wd-dict-get", "/lookup/api/getdict", "Fetch the dictionary again"):
            self.assertIn(mark, js)


if __name__ == "__main__":
    unittest.main()
