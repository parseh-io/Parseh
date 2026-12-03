# SPDX-License-Identifier: GPL-3.0-or-later
"""A language's frequency list (lib/getfreq.py, a0.8.0 lane I), fetched from a local stand-in of its source (no
network): the size said before, the words kept in order and the counts left out (the one format lib/wordpack.py
reads), a file that is not the one measured refused with nothing installed, Stop keeping what came, removal; the
reading help's kind, its credit on /licences/; and the pair's pack said to be behind a list installed, fetched
again or removed after it (lib/wordjobs.py)."""
import hashlib
import http.server
import json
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


class Getter(unittest.TestCase):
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
        self.assertEqual(os.listdir(os.path.join(self.tmp, "corpus")), [])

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

    def test_a_fetched_pack_is_not_called_behind(self):
        self.pack({})
        c = __import__("sqlite3").connect(wordpack.path_for("it", "en"))
        c.execute("INSERT OR REPLACE INTO meta VALUES ('fetched_from', 'desk')")
        c.commit()
        c.close()
        self.freq(later=120)
        self.assertEqual(wordjobs.wordpack_stale("it", "en"), "")


if __name__ == "__main__":
    unittest.main()
