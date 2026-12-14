# SPDX-License-Identifier: GPL-3.0-or-later
"""English's material for a pair without English, the pages' side (a0.8.4, the Words alignment brief's A and F2;
lib/wordbridge.py; docs/words.md "A pair without English: English's material").

No request leaves this test: the sizes are the getters' measured tables (download.probe refuses if asked), the
getters are stand-ins that write the file a real build writes, and the one real getter run is pointed at a port
nothing listens on (a network that refuses)."""
import json
import os
import shutil
import socket
import sqlite3
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import corpus                                                  # noqa: E402
import download                                                # noqa: E402
import getcorpus                                               # noqa: E402
import getdict                                                 # noqa: E402
import lookup                                                  # noqa: E402
import wordbridge                                              # noqa: E402
import wordpack                                                # noqa: E402

GB = 10 ** 9


class Tree(unittest.TestCase):
    """corpus/ and dict/ in a temporary tree, and no request allowed."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="wordbridge-", dir=os.environ.get("TMPDIR"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.corpus = os.path.join(self.tmp, "corpus")
        self.dict = os.path.join(self.tmp, "dict")
        os.makedirs(self.corpus)
        for mod, name, val in ((corpus, "CORPUS_DIR", self.corpus), (wordpack, "CORPUS_DIR", self.corpus),
                               (lookup, "DICT_DIR", self.dict)):
            old = getattr(mod, name)
            setattr(mod, name, val)
            self.addCleanup(setattr, mod, name, old)
        old_probe = download.probe

        def no_probe(*_a, **_k):
            raise AssertionError("a page only looked at sent a request")
        download.probe = no_probe
        self.addCleanup(setattr, download, "probe", old_probe)

    def touch(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        c = sqlite3.connect(path)
        c.execute("CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT)")
        c.execute("INSERT OR REPLACE INTO meta VALUES ('built', '2026-12-13')")
        c.commit()
        c.close()

    def no_fetch(self, *_a, **_k):
        raise AssertionError("nothing was to be fetched")

    def maker(self, calls=None, fail=None, stop=None):
        """A getter that writes the file the real build writes, reporting progress; or fails or stops on cue."""
        def get(*args, progress=None, cancel=None, **_k):
            key = "-".join(args) if len(args) == 2 else args[0]
            if calls is not None:
                calls.append(key)
            if stop == key:
                raise download.Cancelled()
            if fail and key in fail:
                raise fail[key]
            if progress:
                progress(1, 2, "download")
                progress(2, 2, "download")
            path = corpus.path_for(*args) if len(args) == 2 else lookup.path_for(args[0])
            self.touch(path)
            return 1
        return get

    def fa_en(self):
        return corpus.path_for("fa", "en")

    def en_it(self):
        return corpus.path_for("en", "it")

    def en_dict(self):
        return lookup.path_for("en")

    def it_dict(self):
        return lookup.path_for("it")


class Plan(Tree):
    def test_the_card_lists_each_piece_with_its_source_licence_and_sizes_before_the_press(self):
        pl = wordbridge.plan("fa", "it")
        ids = ["sentences:fa-en", "sentences:en-it", "dictionary:en", "dictionary:it"]
        self.assertEqual([r["id"] for r in pl["pieces"]], ids)
        self.assertEqual(pl["get"], ids)
        fe, ei = getcorpus.plan("fa", "en", probe=False), getcorpus.plan("en", "it", probe=False)
        de, di = getdict.plan("en", probe=False), getdict.plan("it", probe=False)
        rows = {r["id"]: r for r in pl["pieces"]}
        self.assertEqual((rows["dictionary:en"]["download"], rows["dictionary:en"]["kept"]),
                         (de["download"], de["kept"]))
        self.assertEqual(rows["dictionary:en"]["download"], 3_431_211_190)       # the measured table: 3.43 GB
        self.assertEqual(rows["dictionary:en"]["kept"], 436_654_080)             # 437 MB
        self.assertEqual(rows["sentences:fa-en"]["download"], fe["download"])
        self.assertEqual(rows["sentences:en-it"]["kept"], ei["kept"])
        self.assertEqual(pl["download"], fe["download"] + ei["download"] + de["download"] + di["download"])
        self.assertEqual(pl["kept"], fe["kept"] + ei["kept"] + de["kept"] + di["kept"])
        # the dictionaries come last: each peak sits on top of what the pieces before it keep
        self.assertEqual(pl["peak"], max(fe["kept"] + ei["kept"] + de["disk_peak"],
                                         fe["kept"] + ei["kept"] + de["kept"] + di["disk_peak"]))
        said = wordbridge.said(pl)
        self.assertEqual(said["button"], "· " + wordbridge.size_text(pl["download"]))
        self.assertIn("The English dictionary (Wiktionary via kaikki.org, CC BY-SA 4.0): 3.43 GB to download, "
                      "437 MB kept", said["lines"])
        fa = [x for x in said["lines"] if x.startswith("Persian–English sentences (Tatoeba, CC BY 2.0 FR")]
        self.assertEqual(len(fa), 1, said["lines"])
        # each outside collection the pair has ticked names its own licence
        for c in getcorpus.collections_for("fa", "en"):
            if c["ticked"]:
                self.assertIn("%s, %s" % (c["name"], c["licence"]), fa[0])

    def test_a_collection_left_out_on_its_pair_is_left_out_of_the_card_too(self):
        keys = [c["key"] for c in getcorpus.collections_for("fa", "en") if c["ticked"]]
        self.assertTrue(keys)
        getcorpus.leave_out("fa", "en", [keys[0]])
        name = [c["name"] for c in getcorpus.collections_for("fa", "en") if c["key"] == keys[0]][0]
        line = [x for x in wordbridge.said(wordbridge.plan("fa", "it"))["lines"] if x.startswith("Persian")][0]
        self.assertNotIn(name, line)

    def test_nothing_extra_is_said_when_everything_is_here(self):
        for p in (self.fa_en(), self.en_it(), self.en_dict(), self.it_dict()):
            self.touch(p)
        pl = wordbridge.plan("fa", "it")
        self.assertEqual(pl["get"], [])
        self.assertEqual((pl["download"], pl["kept"]), (0, 0))
        self.assertEqual(wordbridge.said(pl), {"lines": [], "button": ""})
        self.assertEqual(wordbridge.corpus_note("fa", "it"), "")
        got = wordbridge.fetch("fa", "it", say=lambda *_: None, getters={"sentences": self.no_fetch,
                                                                          "dictionary": self.no_fetch})
        self.assertEqual(got, {"fetched": [], "missing": {}})

    def test_only_the_missing_pieces_are_counted(self):
        self.touch(self.en_dict())
        self.touch(self.it_dict())
        pl = wordbridge.plan("fa", "it")
        self.assertEqual(pl["get"], ["sentences:fa-en", "sentences:en-it"])
        self.assertLess(pl["download"], GB)
        self.assertNotIn("dictionary", " ".join(wordbridge.said(pl)["lines"]))

    def test_a_pair_with_english_gets_nothing(self):
        for code, gloss in (("fa", "en"), ("en", "it"), ("ar.egy", "en")):
            self.assertIsNone(wordbridge.plan(code, gloss))
            self.assertEqual(wordbridge.corpus_note(code, gloss), "")
            self.assertEqual(wordbridge.fetch(code, gloss, getters={"sentences": self.no_fetch}),
                             {"fetched": [], "missing": {}})

    def test_every_pair_without_english(self):
        for code, gloss in (("it", "fa"), ("ja", "it"), ("de", "fa"), ("ar.egy", "it"), ("es", "pt")):
            pl = wordbridge.plan(code, gloss)
            self.assertEqual([r["piece"] for r in pl["pieces"]], ["sentences", "sentences", "dictionary", "dictionary"],
                             (code, gloss))
            # the gloss language as the registry knows it (es-pt: Portuguese is none of its languages)
            import languages
            self.assertEqual(pl["pieces"][-1]["id"], "dictionary:" + languages.get_or_default(gloss).code, (code, gloss))
        egy = wordbridge.plan("ar.egy", "it")["pieces"][0]
        self.assertEqual(egy["pair"], ["ar.egy", "en"])
        self.assertTrue(egy["name"].startswith("Egyptian Arabic–English"))

    def test_a_variety_too_few_english_sentences_goes_without_that_half_said_once(self):
        pl = wordbridge.plan("ar.gulf", "it")
        self.assertEqual(pl["get"], ["sentences:en-it", "dictionary:en", "dictionary:it"])
        self.assertIn("sentences:ar.gulf-en", pl["skipped"])
        lines = wordbridge.said(pl)["lines"]
        self.assertEqual(sum("Gulf" in x for x in lines), 1, lines)
        self.assertIn("too few to fetch", lines[-1])
        got = wordbridge.fetch("ar.gulf", "it", say=lambda *_: None,
                               getters={"sentences": self.maker(), "dictionary": self.maker()})
        self.assertEqual(set(got["missing"]), {"sentences:ar.gulf-en"})

    def test_get_the_sentences_says_the_build_gets_english_material(self):
        note = wordbridge.corpus_note("fa", "it")
        self.assertTrue(note.startswith("Building the practice pack will also get English's material: "
                                        "Persian–English sentences, English–Italian sentences, "
                                        "the English dictionary and the Italian dictionary, "), note)
        self.assertTrue(note.endswith(" to download."), note)

class Fetch(Tree):
    def test_the_sentences_first_the_dictionary_last_on_the_builds_bar(self):
        calls, said, bar = [], [], []
        get = self.maker(calls)
        got = wordbridge.fetch("fa", "it", say=said.append, progress=lambda d, t, ph=None: bar.append((d, t)),
                               getters={"sentences": get, "dictionary": get})
        self.assertEqual(calls, ["fa-en", "en-it", "en", "it"])
        self.assertEqual(got, {"fetched": ["sentences:fa-en", "sentences:en-it", "dictionary:en", "dictionary:it"],
                               "missing": {}})
        self.assertTrue(said[0].startswith("Getting English's material, 1 of 4: Persian–English sentences ("), said)
        self.assertTrue(said[1].startswith("Getting English's material, 2 of 4: English–Italian sentences ("), said)
        self.assertTrue(said[2].startswith("Getting English's material, 3 of 4: the English dictionary (3.43 GB)"))
        self.assertEqual(said[3], "Getting the Italian dictionary, 4 of 4 (779 MB)")
        self.assertEqual(len(bar), 8)
        self.assertEqual(wordbridge.plan("fa", "it")["get"], [])

    def test_stop_is_the_builds_stop_and_keeps_what_came(self):
        calls = []
        get = self.maker(calls, stop="en-it")
        with self.assertRaises(download.Cancelled):
            wordbridge.fetch("fa", "it", say=lambda *_: None, getters={"sentences": get, "dictionary": get})
        self.assertEqual(calls, ["fa-en", "en-it"])                  # the dictionary was never started
        self.assertTrue(os.path.isfile(self.fa_en()))
        self.assertFalse(os.path.isfile(self.en_it()))
        self.assertEqual(wordbridge.plan("fa", "it")["get"], ["sentences:en-it", "dictionary:en", "dictionary:it"])

    def test_a_piece_that_fails_does_not_fail_the_build_and_says_why(self):
        calls, said = [], []
        get = self.maker(calls, fail={"en": SystemExit("getdict: could not download (timed out)")})
        got = wordbridge.fetch("fa", "it", say=said.append, getters={"sentences": get, "dictionary": get})
        self.assertEqual(got, {"fetched": ["sentences:fa-en", "sentences:en-it"],
                               "missing": {"dictionary:en": "no network", "dictionary:it": "no network"}})
        self.assertIn("Without the English dictionary: no network", said)

    def test_after_no_network_the_next_pieces_wait_for_nothing(self):
        calls = []
        get = self.maker(calls, fail={"fa-en": SystemExit("getcorpus: could not download (<urlopen error "
                                                         "[Errno 111] Connection refused>)")})
        got = wordbridge.fetch("fa", "it", say=lambda *_: None, getters={"sentences": get, "dictionary": get})
        self.assertEqual(calls, ["fa-en"])
        self.assertEqual(got["missing"], {"sentences:fa-en": "no network", "sentences:en-it": "no network",
                                          "dictionary:en": "no network", "dictionary:it": "no network"})

    def test_a_piece_with_too_little_disk_for_its_peak_is_not_started(self):
        calls = []
        get = self.maker(calls)
        got = wordbridge.fetch("fa", "it", say=lambda *_: None, getters={"sentences": get, "dictionary": get},
                               free=lambda path: 2 * GB)
        self.assertEqual(calls, ["fa-en", "en-it", "it"])          # Italian's peak (0.94 GB) fits in the 2 GB left
        self.assertEqual(got["missing"], {"dictionary:en": "too little disk: 3.87 GB needed"})

    def test_a_resumed_build_waits_for_wifi_with_each_pieces_size(self):
        held = []
        get = self.maker()
        wordbridge.fetch("fa", "it", say=lambda *_: None, hold=held.append,
                         getters={"sentences": get, "dictionary": get})
        pl_sizes = [getcorpus.plan("fa", "en", probe=False)["download"],
                    getcorpus.plan("en", "it", probe=False)["download"], 3_431_211_190, 779_439_733]
        self.assertEqual(held, pl_sizes)

    def test_the_real_getter_on_a_network_that_refuses(self):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()                                                    # nothing listens there now
        old = getcorpus.BASE, getcorpus.USER_LANGUAGES
        self.addCleanup(lambda: (setattr(getcorpus, "BASE", old[0]), setattr(getcorpus, "USER_LANGUAGES", old[1])))
        getcorpus.BASE = "http://127.0.0.1:%d/exports" % port
        getcorpus.USER_LANGUAGES = "http://127.0.0.1:%d/user_languages.tar.bz2" % port
        old_outside = getcorpus.OUTSIDE
        getcorpus.OUTSIDE = False
        self.addCleanup(setattr, getcorpus, "OUTSIDE", old_outside)
        got = wordbridge.fetch("fa", "it", say=lambda *_: None, getters={"dictionary": self.no_fetch})
        self.assertEqual(got, {"fetched": [], "missing": {"sentences:fa-en": "no network",
                                                          "sentences:en-it": "no network",
                                                          "dictionary:en": "no network",
                                                          "dictionary:it": "no network"}})


class Behind(Tree):
    def pack(self, code, gloss, **meta):
        path = wordpack.path_for(code, gloss)
        c = sqlite3.connect(path)
        c.execute("CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT)")
        for k, v in dict({"lang": code, "gloss": gloss}, **meta).items():
            c.execute("INSERT INTO meta VALUES (?, ?)", (k, v if isinstance(v, str) else json.dumps(v)))
        c.commit()
        c.close()
        return wordbridge.pack_meta(code, gloss)

    def test_a_piece_built_without_and_here_now_makes_the_pack_behind_one_fetched_again_does_not(self):
        m = self.pack("fa", "it", bridge={"sentences:fa-en": {"built": "2026-12-01"},
                                          "sentences:en-it": {"missing": "no network"},
                                          "dictionary:en": {"built": "2026-12-01"}})
        self.touch(self.fa_en())
        self.touch(self.en_dict())                                   # fetched again: newer, not behind
        self.assertEqual(wordbridge.behind("fa", "it"), [])
        self.touch(self.en_it())
        self.assertEqual(wordbridge.behind("fa", "it", m), ["sentences:en-it"])

    def test_settings_remove_says_which_packs_are_built_with_it(self):
        self.pack("fa", "it")
        self.pack("ja", "it")
        self.pack("fa", "en")
        u = wordbridge.uses()
        self.assertEqual(u["corpus:fa-en"], ["Persian glossed in Italian"])
        self.assertEqual(u["corpus:en-it"], ["Persian glossed in Italian", "Japanese glossed in Italian"])
        self.assertEqual(u["dict:en"], ["Persian glossed in Italian", "Japanese glossed in Italian"])
        self.assertEqual(u["dict:it"], ["Persian glossed in Italian", "Japanese glossed in Italian"])
        self.assertNotIn("corpus:fa-it", u)
        self.assertEqual(wordbridge.remove_note("corpus", "fa-en", u),
                         "The practice pack of Persian glossed in Italian is built with it; its next build gets it "
                         "again.")
        self.assertEqual(wordbridge.remove_note("dict", "en", u),
                         "The practice packs of Persian glossed in Italian and Japanese glossed in Italian are built "
                         "with it; their next build gets it again.")
        self.assertEqual(wordbridge.remove_note("dict", "fa", u), "")
        import lookuppage
        self.assertEqual(lookuppage.pack_uses(), u)


class CheckLine(Tree):
    CHECK = {"meanings": {"words": 875, "function": 509, "examples": ["non", "il", "di"]},
             "helps": {"helps": 1204, "unsaid": 3}, "aligned": 0, "through_english": False,
             "compounds": {"found": 17, "kept": 1, "sentences": 2}, "piece_cards": 0, "over": ["meanings"]}

    def test_over_a_limit_the_numbers_in_plain_words(self):
        line = wordbridge.check_line({"lang": "fa", "gloss": "en", "check": json.dumps(self.CHECK)})
        self.assertEqual(line, {"line": '509 of 875 meanings are words like "non" or "il"', "action": None})

    def test_built_without_english_sentences_offline_offers_build_it_again_once_online(self):
        m = {"lang": "fa", "gloss": "it", "check": json.dumps(self.CHECK),
             "bridge": json.dumps({"sentences:fa-en": {"missing": "no network"},
                                   "sentences:en-it": {"missing": "no network"},
                                   "dictionary:en": {"built": "2026-12-01"}})}
        self.assertEqual(wordbridge.check_line(m)["line"],
                         '509 of 875 meanings are words like "non" or "il"; it was built without English\'s '
                         'sentences: Build it again once online')
        self.touch(self.fa_en())
        self.touch(self.en_it())
        self.assertEqual(wordbridge.check_line(m), {
            "line": '509 of 875 meanings are words like "non" or "il"; it was built without English\'s sentences: '
                    'Build it again', "action": "rebuild"})

    def test_helps_over_and_the_disk(self):
        ck = dict(self.CHECK, helps={"helps": 1204, "unsaid": 300}, over=["meanings", "helps"])
        m = {"lang": "fa", "gloss": "it", "check": json.dumps(ck),
             "bridge": json.dumps({"dictionary:en": {"missing": "too little disk: 3.87 GB needed"}})}
        self.assertEqual(wordbridge.check_line(m)["line"],
                         '509 of 875 meanings are words like "non" or "il"; 300 of 1,204 helps show a meaning their '
                         'sentence does not give; it was built without the English dictionary: Build it again once '
                         'there is room')

    def test_nothing_over_nothing_said_and_a_half_never_offered_has_no_action(self):
        self.assertIsNone(wordbridge.check_line({"check": json.dumps(dict(self.CHECK, over=[]))}))
        self.assertIsNone(wordbridge.check_line({}))
        self.assertIsNone(wordbridge.check_line({"check": "not json"}))
        m = {"lang": "ar.gulf", "gloss": "it", "check": json.dumps(self.CHECK),
             "bridge": json.dumps({"sentences:ar.gulf-en": {"missing": "Tatoeba has only 81 Gulf Arabic "
                                                                        "sentences translated into English, too "
                                                                        "few to fetch"}})}
        self.assertEqual(wordbridge.check_line(m), {"line": '509 of 875 meanings are words like "non" or "il"',
                                                    "action": None})


class GlossDictionary(Tree):
    """The gloss language's own dictionary is a piece of every pair without English (the owner, 2026-12-14: "Yes,
    add it to the pieces"): its word forms ("devo", "mani", "libri") tie the translations' words to the meanings
    English's tables name.  Said before the press, fetched after English's, missing with a reason, in meta `bridge`,
    behind when it comes later, in Settings' Remove."""

    def test_the_card_names_it_with_its_source_licence_and_measured_sizes(self):
        pl = wordbridge.plan("fa", "it")
        row = {r["id"]: r for r in pl["pieces"]}["dictionary:it"]
        self.assertEqual((row["download"], row["kept"], row["measured"]), (779_439_733, 159_416_320, True))
        self.assertEqual(row["name"], "the Italian dictionary")
        self.assertIn("The Italian dictionary (Wiktionary via kaikki.org, CC BY-SA 4.0), for its word forms: "
                      "779 MB to download, 159 MB kept", wordbridge.said(pl)["lines"])
        self.assertEqual(wordbridge.said(pl)["lines"][0], "Neither language is English, so the build first gets "
                         "English's material and the Italian dictionary, which help it find each word's meaning:")
        de_fa = {r["id"]: r for r in wordbridge.plan("de", "fa")["pieces"]}
        self.assertEqual((de_fa["dictionary:fa"]["download"], de_fa["dictionary:fa"]["kept"]),
                         (95_770_880, 22_503_424))

    def test_already_here_it_is_neither_counted_nor_said(self):
        self.touch(self.it_dict())
        pl = wordbridge.plan("fa", "it")
        self.assertNotIn("dictionary:it", pl["get"])
        self.assertNotIn("Italian dictionary", " ".join(wordbridge.said(pl)["lines"]))
        self.assertEqual(wordbridge.said(pl)["lines"][0], "Neither language is English, so the build first gets "
                         "English's material, which helps it find each word's meaning:")
        calls = []
        get = self.maker(calls)
        wordbridge.fetch("fa", "it", say=lambda *_: None, getters={"sentences": get, "dictionary": get})
        self.assertEqual(calls, ["fa-en", "en-it", "en"])

    def test_it_fails_alone_without_failing_the_build(self):
        get = self.maker(fail={"it": SystemExit("getdict: it could not be read")})
        said = []
        got = wordbridge.fetch("fa", "it", say=said.append, getters={"sentences": get, "dictionary": get})
        self.assertEqual(got["missing"], {"dictionary:it": "it could not be fetched"})
        self.assertIn("Without the Italian dictionary: it could not be fetched", said)

    def test_too_little_disk_for_it_alone(self):
        # Italian's peak is 0.94 GB: with 0.5 GB left only it waits (the English dictionary is here)
        self.touch(self.en_dict())
        got = wordbridge.fetch("fa", "it", say=lambda *_: None, free=lambda path: GB // 2,
                               getters={"sentences": self.maker(), "dictionary": self.maker()})
        self.assertEqual(got["missing"]["dictionary:it"], "too little disk: 939 MB needed")

    def pack(self, bridge):
        path = wordpack.path_for("fa", "it")
        c = sqlite3.connect(path)
        c.execute("CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT)")
        for k, v in (("lang", "fa"), ("gloss", "it"), ("bridge", json.dumps(bridge))):
            c.execute("INSERT INTO meta VALUES (?, ?)", (k, v))
        c.commit()
        c.close()
        return path

    def test_the_pack_records_it_and_is_behind_when_it_comes_later(self):
        # the build's own record names English's three pieces (wordpack.bridge_pieces); the gloss dictionary is
        # added beside them, with its reason
        path = self.pack({"sentences:fa-en": {"built": "2026-12-13"}, "sentences:en-it": {"built": "2026-12-13"},
                          "dictionary:en": {"built": "2026-12-13"}})
        wordbridge.record(path, "fa", "it", {"dictionary:it": "no network"})
        got = wordbridge.bridge_of(wordbridge.pack_meta("fa", "it"))
        self.assertEqual(got["dictionary:it"], {"missing": "no network"})
        self.assertEqual(got["dictionary:en"], {"built": "2026-12-13"})
        self.assertEqual(wordbridge.behind("fa", "it"), [])
        self.touch(self.it_dict())
        self.assertEqual(wordbridge.behind("fa", "it"), ["dictionary:it"])
        self.assertEqual(wordbridge.what(["dictionary:it"]), "the Italian dictionary")

    def test_built_with_it_the_pack_says_its_date(self):
        self.touch(self.it_dict())
        path = self.pack({"dictionary:en": {"built": "2026-12-13"}})
        wordbridge.record(path, "fa", "it", {})
        self.assertEqual(wordbridge.bridge_of(wordbridge.pack_meta("fa", "it"))["dictionary:it"],
                         {"built": "2026-12-13"})

    def test_what_names_every_piece_missing(self):
        self.assertEqual(wordbridge.what(["sentences:fa-en"]), "English's sentences")
        self.assertEqual(wordbridge.what(["dictionary:en"]), "the English dictionary")
        self.assertEqual(wordbridge.what(["sentences:fa-en", "dictionary:en"]), "English's sentences and dictionary")
        self.assertEqual(wordbridge.what(["dictionary:en", "dictionary:it"]),
                         "the English dictionary and the Italian dictionary")
        self.assertEqual(wordbridge.what(["sentences:en-it", "dictionary:it"]),
                         "English's sentences and the Italian dictionary")

    def test_the_check_line_names_it_and_waits_for_the_network(self):
        m = {"lang": "fa", "gloss": "it", "check": json.dumps(CheckLine.CHECK),
             "bridge": json.dumps({"dictionary:en": {"built": "2026-12-01"}, "dictionary:it": {"missing": "no network"}})}
        self.assertEqual(wordbridge.check_line(m)["line"],
                         '509 of 875 meanings are words like "non" or "il"; it was built without the Italian '
                         'dictionary: Build it again once online')

    def test_settings_remove_names_the_packs_that_use_it(self):
        self.pack({})
        self.assertEqual(wordbridge.remove_note("dict", "it"),
                         "The practice pack of Persian glossed in Italian is built with it; its next build gets it "
                         "again.")


if __name__ == "__main__":
    unittest.main()
