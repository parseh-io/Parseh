# SPDX-License-Identifier: GPL-3.0-or-later
"""The collections from outside Tatoeba fetched with a pair's sentences
(lib/getcorpus.py and lib/outside/collect.py, the a0.8.0 words improvements
6.8): what plan() says of them, what build() keeps and leaves out and why, the
person's choice, and a collection that fails without failing the pair.

    python3 -m unittest tests.test_outside_corpus

Tatoeba's exports are tests/test_corpus_words.py's fixtures; the collections'
readers are replaced by small ones here, so nothing is downloaded (each reader's
own checks are tests/test_outside.py's).
"""
import json
import os
import re
import sqlite3
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import test_corpus_words as T     # noqa: E402
import corpus                     # noqa: E402
import download                   # noqa: E402
import getcorpus                  # noqa: E402
import languages                  # noqa: E402
import outside                    # noqa: E402
from outside import collect        # noqa: E402

# Tatoeba's: one more pair, long enough for the corpus's range (4 to 15 words)
EXPORTS = dict(T.EXPORTS)
EXPORTS["pes-eng_links.tsv.bz2"] = T._bz2("1\t11\n5\t15\n6\t16\n7\t17\n8\t18\n40\t41\n")
EXPORTS["pes_sentences_detailed.tsv.bz2"] = T._bz2(T.bz2.decompress(T.EXPORTS["pes_sentences_detailed.tsv.bz2"])
                                                   .decode("utf-8") + "40\tpes\tمن هر روز یک کتاب می‌خوانم.\tali"
                                                   "\t2020-01-01 00:00:00\t\\N\n")
EXPORTS["eng_sentences_detailed.tsv.bz2"] = T._bz2(T.bz2.decompress(T.EXPORTS["eng_sentences_detailed.tsv.bz2"])
                                                   .decode("utf-8") + "41\teng\tI read a book every day.\ttom"
                                                   "\t2020-01-01 00:00:00\t\\N\n")


def fake_fetch(url, dest, **kw):
    name = url.rsplit("/", 1)[-1]
    if name not in EXPORTS:
        raise T.urllib.error.HTTPError(url, 404, "Not Found", {}, None)
    with open(dest, "wb") as f:
        f.write(EXPORTS[name])


CV = {"collection": "CoVoST 2", "licence": "CC0", "link": "https://github.com/facebookresearch/covost"}
GV = {"collection": "Global Voices", "licence": "CC BY 3.0", "title": "خبر", "author": "Ali",
      "translator": "Sara", "title_other": "News", "author_other": "Ali", "translator_other": "Tom",
      "link": "https://fa.globalvoices.org/a", "link_other": "https://globalvoices.org/a"}
VOICE = {"collection": "Mozilla Common Voice", "licence": "CC0", "link": "https://github.com/common-voice/x"}
TREE = {"collection": "UD_Persian-PerDT", "licence": "CC BY-SA 4.0", "paper": "Rasooli et al. 2020",
        "release": "UD 2.19", "link": "https://github.com/UniversalDependencies/UD_Persian-PerDT"}

PARK = "ما دیروز با دوستانم به پارک رفتیم."
READERS = {
    "covost": [outside.Pair(PARK, "Yesterday we went to the park with my friends.", "covost:fa_en:1", CV, 0),
               # the same words as Tatoeba's pair 40: already Tatoeba's
               outside.Pair("من هر روز یک کتاب می‌خوانم!", "Every day I read one book.", "covost:fa_en:2", CV, 0),
               # two words: outside the corpus's range
               outside.Pair("سلام دوست.", "Hello friend.", "covost:fa_en:3", CV, 0)],
    "globalvoices": [outside.Pair("خبرنگاران دیروز در شهر جمع شدند.", "Journalists gathered in the city yesterday.",
                                  "globalvoices:a:1", GV, outside.PIVOTED),
                     # CoVoST's first pair in other words: already in another collection
                     outside.Pair(PARK, "We went to the park yesterday with my friends.", "globalvoices:a:3", GV, 2),
                     outside.Pair("ایستگاه قطار کجاست لطفا بگویید؟", "Where is the train station, please tell me?",
                                  "globalvoices:a:4", GV, 2),
                     # English on the Persian side, the same as the English
                     outside.Pair("The journalists gathered in the city yesterday.",
                                  "The journalists gathered in the city yesterday.", "globalvoices:a:2", GV, 2)],
    "commonvoice": [outside.Solo("پدرم هر صبح یک چای سبز می‌نوشد.", "commonvoice:fa:1", VOICE, None),
                    # Tatoeba's own sentence with no translation (15), and Tatoeba's pair 40 with other words
                    outside.Solo("دوست من در یک کتابفروشی کار می‌کند.", "commonvoice:fa:2", VOICE, None),
                    outside.Solo("من هر روز یک کتاب می‌خوانم", "commonvoice:fa:3", VOICE, None)],
    "UD_Persian-PerDT": [outside.Solo("مادرم امروز نان تازه پخت.", "ud:UD_Persian-PerDT:train:7", TREE,
                                      [("مادرم", "مادر", "NOUN"), ("امروز", "امروز", "ADV"), ("نان", "نان", "NOUN"),
                                       ("تازه", "تازه", "ADJ"), ("پخت", "پخت#پز", "VERB")])],
}


def entry(key, kind, group):
    return {"key": key, "name": {"covost": "CoVoST 2", "globalvoices": "Global Voices",
                                 "commonvoice": "Mozilla Common Voice", "storybooks": "African Storybook"}.get(key, key),
            "licence": "CC0", "where": "a fixture", "kind": kind, "group": group, "download": 1000,
            "sentences": 3, "kept": 900, "measured": True, "why": ""}


OFFERED = [entry("covost", "pairs", 0), entry("storybooks", "pairs", 0), entry("globalvoices", "pairs", 2), entry("commonvoice", "solo", 2), entry("UD_Persian-PerDT", "solo", 3)]


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="parseh-outside-corpus-")
        self.dir = os.path.join(self.tmp.name, "corpus")
        self.asked = []

        def fetch(key, code, gloss, workdir, counts, **kw):
            self.asked.append((key, code, gloss, len(kw.get("extra") or ())))
            if key == "storybooks":
                raise outside.Refused("the stories of global-asp/global-asp are not the ones this Parseh was "
                                      "written for, so they were not used")
            for x in READERS[key]:
                counts.take()
                yield x

        self.patches = [patch.object(corpus, "CORPUS_DIR", self.dir),
                        patch.object(collect, "offered", lambda code, gloss: [dict(x) for x in OFFERED]),
                        patch.object(collect, "fetch", fetch),
                        patch.object(collect, "where", lambda key, code, gloss: ("https://example.org/" + key, "ab")),
                        patch.object(download, "fetch", fake_fetch),
                        patch.object(download, "probe", T.fake_probe),
                        patch.object(getcorpus, "PIVOT_BELOW", 0),
                        # nothing here reaches the network (the authors' levels included)
                        patch("urllib.request.urlopen", side_effect=OSError("no network in this test"))]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def build(self, **kw):
        return getcorpus.build("fa", "en", say=lambda m: None, **kw)

    def rows(self, sql, *a):
        c = sqlite3.connect(corpus.path_for("fa", "en"))
        try:
            return c.execute(sql, a).fetchall()
        finally:
            c.close()


class Build(Case):
    def test_each_collection_kept_apart_with_what_it_left_out_and_why(self):
        self.build()
        xp = {r[0]: r[1:] for r in self.rows("SELECT ref, src, coll, grp, piv, credit FROM xpair")}
        self.assertEqual(set(xp), {"covost:fa_en:1", "globalvoices:a:1", "globalvoices:a:4"})
        self.assertEqual(xp["covost:fa_en:1"][1:4], ("covost", 0, 0))
        self.assertEqual(xp["covost:fa_en:1"][4], "", "a CoVoST pair's credit is its collection's")
        self.assertEqual(xp["globalvoices:a:1"][1:4], ("globalvoices", 2, 1), "translated on both sides: pivoted")
        self.assertIn("translated by Sara", json.loads(xp["globalvoices:a:1"][4])["credit"])
        self.assertEqual(json.loads(xp["globalvoices:a:1"][4])["link_other"], GV["link_other"])
        # the reading help's tables hold none of them
        self.assertEqual(self.rows("SELECT COUNT(*) FROM pair WHERE src = ?", PARK), [(0,)])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM xtok t JOIN xpair p ON p.id = t.xpair_id "
                                   "WHERE p.ref = 'covost:fa_en:1'"), [(len(corpus.words_of("fa", PARK)),)])
        coll = {r[0]: r[1:] for r in self.rows("SELECT key, kind, sentences, credit, left_out, url FROM coll")}
        self.assertEqual(coll["covost"][:2], ("pairs", 1))
        self.assertIn("CoVoST 2 (Wang, Wu, Pino, 2020)", json.loads(coll["covost"][2])["credit"])
        left = json.loads(coll["covost"][3])
        self.assertEqual((left["left out: already Tatoeba's"], left["left out: outside the corpus's length range"]),
                         (1, 1))
        self.assertEqual(json.loads(coll["globalvoices"][3])["left out: already in another collection"], 1)
        self.assertEqual(json.loads(coll["globalvoices"][3])["left out: the same text on both sides"], 1)
        self.assertEqual(coll["covost"][4], "https://example.org/covost")
        # 6.8: what stays of a fetched file is the table of what was taken, with its address, date and sha256
        kept = self.rows("SELECT url, sha256, fetched FROM coll WHERE key = 'covost'")[0]
        self.assertEqual(kept, ("https://example.org/covost", "ab", time.strftime("%Y-%m-%d")))

    def test_the_sentences_nobody_translated_come_after_tatoebas(self):
        self.build()
        solo = {r[0]: r[1:] for r in self.rows("SELECT ref, coll, grp, credit, ana FROM solo")}
        self.assertEqual(solo["commonvoice:fa:1"][:3], ("commonvoice", 2, ""))
        self.assertEqual(solo["ud:UD_Persian-PerDT:train:7"][:2], ("UD_Persian-PerDT", 3))
        self.assertEqual(json.loads(solo["ud:UD_Persian-PerDT:train:7"][3])[4], ["پخت", "پخت#پز", "VERB"])
        self.assertNotIn("commonvoice:fa:2", solo, "Tatoeba's own sentence is Tatoeba's")
        self.assertNotIn("commonvoice:fa:3", solo, "Tatoeba's pair 40, its full stop aside")
        left = json.loads(self.rows("SELECT left_out FROM coll WHERE key = 'commonvoice'")[0][0])
        self.assertEqual(left["left out: already Tatoeba's"], 2)
        self.assertEqual(json.loads(self.rows("SELECT credit FROM coll WHERE key = 'UD_Persian-PerDT'")[0][0])["cite"],
                         "Rasooli et al. 2020")

    def test_a_collection_that_fails_leaves_the_pair_built_and_says_why(self):
        self.assertGreater(self.build(), 0)
        state = json.loads(corpus.about("fa", "en")["outside"])
        self.assertEqual(state["storybooks"]["state"], "could not be had")
        self.assertIn("not the ones this Parseh was written for", state["storybooks"]["why"])
        self.assertEqual(state["covost"]["state"], "taken")
        self.assertEqual(self.rows("SELECT COUNT(*) FROM xpair WHERE coll = 'storybooks'"), [(0,)])
        self.assertNotIn("storybooks", {r[0] for r in self.rows("SELECT key FROM coll")})

    def test_global_voices_is_trained_on_tatoebas_pairs_too(self):
        self.build()
        gv = [a for a in self.asked if a[0] == "globalvoices"]
        self.assertEqual(len(gv), 1)
        self.assertGreaterEqual(gv[0][3], 5, "Tatoeba's pairs are passed as `extra`")

    def test_a_collection_the_person_left_out_is_not_fetched(self):
        getcorpus.leave_out("fa", "en", ["globalvoices", "commonvoice"])
        self.build()
        self.assertNotIn("globalvoices", [a[0] for a in self.asked])
        self.assertNotIn("commonvoice", [a[0] for a in self.asked])
        state = json.loads(corpus.about("fa", "en")["outside"])
        self.assertEqual(state["globalvoices"]["state"], "left out by you")
        # Global Voices' pairs are not "already in another collection": they are not there at all
        self.assertEqual(self.rows("SELECT COUNT(*) FROM xpair WHERE coll = 'globalvoices'"), [(0,)])
        getcorpus.leave_out("fa", "en", [])
        self.assertFalse(os.path.exists(getcorpus.choice_path("fa", "en")), "ticked again: nothing kept")

    def test_the_plan_lists_them_each_ticked_and_their_size_joins(self):
        p = getcorpus.plan("fa", "en", probe=False)
        self.assertEqual([c["key"] for c in p["collections"]], [x["key"] for x in OFFERED])
        self.assertTrue(all(c["ticked"] for c in p["collections"]))
        self.assertEqual(p["outside"], 1000 * len(OFFERED))
        base = getcorpus.MEASURED[("fa", "en")][0] + getcorpus.USER_LANGUAGES_BYTES
        self.assertEqual(p["download"], base + p["outside"])
        getcorpus.leave_out("fa", "en", ["covost"])
        p = getcorpus.plan("fa", "en", probe=False)
        self.assertFalse([c for c in p["collections"] if c["key"] == "covost"][0]["ticked"])
        self.assertEqual(p["download"], base + 1000 * (len(OFFERED) - 1))


class Offered(unittest.TestCase):
    def test_a_variety_gets_only_what_is_written_in_it_and_nothing_is(self):
        self.assertEqual(collect.offered("ar.egy", "en"), [])
        self.assertEqual(collect.offered("ar.lev", "en"), [])

    def test_persian_has_all_seven_kinds_in_drawing_order(self):
        got = [c["key"] for c in collect.offered("fa", "en")]
        self.assertEqual(got, ["covost", "storybooks", "globalvoices", "mizan", "commonvoice",
                               "UD_Persian-PerDT", "UD_Persian-Seraji"])
        self.assertEqual([c["key"] for c in collect.offered("en", "fa")][:4], got[:4],
                         "a pair and its reverse use the same pairs")

    def test_mizan_ranks_by_the_side_studied_and_says_its_size(self):
        # a0.8.4: the English is the original, the Persian the translation (the rule of CoVoST's translated half)
        from outside import mizan
        fa = {c["key"]: c for c in collect.offered("fa", "en")}["mizan"]
        en = {c["key"]: c for c in collect.offered("en", "fa")}["mizan"]
        self.assertEqual(en["group"], outside.GLOBAL_VOICES, "English learned: level with Global Voices")
        self.assertEqual(fa["group"], corpus.COVOST_TRANSLATED_GROUP, "Persian learned: after all written in it")
        self.assertEqual(outside.TRANSLATION_STUDIED, corpus.COVOST_TRANSLATED_GROUP)
        self.assertIn("mizan", corpus.PAIR_GROUPS)
        for c in (fa, en):
            self.assertEqual((c["name"], c["licence"], c["kind"]), ("Mizan", "CC BY 4.0", "pairs"))
            self.assertEqual(c["download"], mizan.FILE[0], "its one package, measured")
            self.assertTrue(c["measured"] and c["sentences"] > 0 and c["kept"] > 0, c)
            self.assertIn("OPUS", c["where"])
        # what it keeps is the corpus's measured growth, not PAIR_BYTES a pair (its sentences are longer)
        self.assertEqual((fa["kept"], en["kept"]), (collect.KEPT[("mizan", "fa")], collect.KEPT[("mizan", "en")]))
        self.assertGreater(fa["kept"], fa["sentences"] * collect.PAIR_BYTES)
        self.assertEqual(collect.where("mizan", "fa", "en"), (mizan.URL, mizan.FILE[2]))
        self.assertTrue(mizan.URL.startswith("https://object.pouta.csc.fi/OPUS-MIZAN/"), "OPUS's store only")

    def test_a_global_voices_estimate_is_never_more_than_its_zips(self):
        # (Spanish's link file is 4 MB: 150 bytes of English a link byte would be 1.26 GB of a 366 MB zip)
        from outside import globalvoices
        for code in ("es", "fr", "it"):
            gv = [c for c in collect.offered(code, "en") if c["key"] == "globalvoices"][0]
            lf = globalvoices.FILES[globalvoices.link_file(code, "en")][0]
            own = globalvoices.FILES["%s.zip" % globalvoices.opus(code)][0]
            self.assertLessEqual(gv["download"], lf + own + globalvoices.FILES["en.zip"][0], code)

    def test_covost_without_its_library_is_listed_with_the_reason(self):
        from outside import covost
        with patch.object(covost, "available", return_value=(False, "CoVoST 2 is left out: no pyarrow.")):
            got = {c["key"]: c for c in collect.offered("ca", "en")}
            self.assertEqual(got["covost"]["why"], "CoVoST 2 is left out: no pyarrow.")
            with tempfile.TemporaryDirectory(prefix="parseh-outside-plan-") as tmp, \
                    patch.object(corpus, "CORPUS_DIR", tmp):
                self.assertFalse({c["key"]: c for c in getcorpus.collections_for("ca", "en")}["covost"]["ticked"])

    def test_hindi_has_storyweaver_and_no_covost(self):
        got = [c["key"] for c in collect.offered("hi", "en")]
        self.assertIn("storyweaver", got)
        self.assertNotIn("covost", got)


class EveryLanguage(unittest.TestCase):
    """Which languages each collection is offered for, held against what the improvements brief names: CoVoST
    for Persian, Catalan and Arabic, each with English, both ways (6.1); the stories for every language (6.2);
    Global Voices for every language its files pair with English (6.5); Common Voice for every language that has
    the file (6.6).  A variety gets none of them (6.8)."""

    LANGS = [c for c in languages.LANGS if c != "en"]

    def keys(self, code, gloss):
        with patch("outside.covost.available", return_value=(True, "")):
            return {c["key"] for c in collect.offered(code, gloss)}

    def offered_for(self, key):
        return {(a, b) for a in languages.LANGS for b in languages.LANGS if a != b and key in self.keys(a, b)}

    def with_english(self, langs):
        return {(x, "en") for x in langs} | {("en", x) for x in langs}

    def test_covost_persian_catalan_and_arabic_with_english_both_ways(self):
        self.assertEqual(self.offered_for("covost"), self.with_english({"fa", "ca", "ar"}))

    def test_the_stories_every_language_with_english(self):
        self.assertEqual(self.offered_for("storybooks"), self.with_english(self.LANGS))

    def test_global_voices_every_language_its_files_pair_with_english(self):
        from outside import globalvoices
        paired = {x for x in self.LANGS if globalvoices.link_file(x, "en") in globalvoices.FILES}
        self.assertTrue({"ar", "ca", "fa", "hi"} <= paired, "the four the brief measured")
        self.assertEqual(self.offered_for("globalvoices"), self.with_english(paired))
        for x in paired:            # and each one offered can be fetched: its link file and its stories pinned
            for name in (globalvoices.link_file(x, "en"), "%s.zip" % globalvoices.opus(x), "en.zip"):
                size, etag, _sha = globalvoices.FILES[name]
                self.assertTrue(size > 0 and re.fullmatch(r"[0-9a-f]{32}", etag), (x, name))

    def test_common_voice_every_language_that_has_the_file(self):
        from outside import commonvoice
        have = set(commonvoice.FILES)
        self.assertTrue({"fa", "hi", "ar", "ca"} <= have, "the four the brief counted")
        self.assertTrue(have <= set(languages.LANGS))
        # sentences with no translation: offered for the language learned, whatever the gloss language
        self.assertEqual(self.offered_for("commonvoice"),
                         {(a, b) for a in have for b in languages.LANGS if a != b})
        for code, (_folder, size, sha) in commonvoice.FILES.items():
            self.assertTrue(size > 0 and re.fullmatch(r"[0-9a-f]{64}", sha), code)

    def test_mizan_persian_with_english_both_ways(self):
        self.assertEqual(self.offered_for("mizan"), self.with_english({"fa"}))

    def test_a_variety_gets_none(self):
        for L in languages.LANGS.values():
            for v in L.varieties:
                code = "%s.%s" % (L.code, v["key"])
                self.assertEqual(self.keys(code, "en") | self.keys("en", code), set(), code)


class TickedOnTheRealList(unittest.TestCase):
    """Decided with the owner (the brief after the second evaluation, 4 and 5): Global Voices and CoVoST are
    ticked at first, as every collection is, on the list a pair really has -- not a fixture's."""

    def test_every_collection_of_persian_is_ticked_at_first(self):
        with tempfile.TemporaryDirectory(prefix="parseh-outside-ticked-") as tmp, \
                patch.object(corpus, "CORPUS_DIR", tmp), patch("outside.covost.available", return_value=(True, "")):
            got = {c["key"]: c["ticked"] for c in getcorpus.collections_for("fa", "en")}
            self.assertEqual(got, {"covost": True, "storybooks": True, "globalvoices": True, "mizan": True,
                                   "commonvoice": True, "UD_Persian-PerDT": True, "UD_Persian-Seraji": True})
            p = getcorpus.plan("fa", "en", probe=False)
            self.assertTrue(all(c["ticked"] for c in p["collections"]))
            self.assertEqual(p["outside"], sum(c["download"] for c in p["collections"]))

    def test_where_each_comes_from_is_kept_with_its_digests(self):
        # collect.where, what the corpus's `coll` table keeps (6.8: "a fixed address ... with the file's sha256")
        with patch("outside.covost.available", return_value=(True, "")):
            for code in ("fa", "ca", "hi", "es"):
                for c in collect.offered(code, "en"):
                    url, shas = collect.where(c["key"], code, "en")
                    self.assertTrue(url.startswith("https://"), (code, c["key"], url))
                    for sha in shas.split(","):
                        self.assertRegex(sha, r"^[0-9a-f]{64}$", (code, c["key"]))


class Language(unittest.TestCase):
    def test_english_where_catalan_should_be(self):
        self.assertEqual(outside.wrong_language("ca", "en", "The journalists said that they were there.",
                                                "The reporters said that they were there."), "English on both sides")
        self.assertEqual(outside.wrong_language("en", "ca", "It is raining.",
                                                "This is what they have been doing with the rest of it."),
                         "English on both sides")
        self.assertEqual(outside.wrong_language("ca", "en", "Els periodistes eren a la plaça.",
                                                "The journalists were in the square."), "")
        # words several languages share are no sign of English
        self.assertEqual(outside.wrong_language("es", "en", "He comido a las dos y has venido tarde.",
                                                "I ate at two and you came late."), "")
        self.assertEqual(outside.wrong_language("de", "en", "Was will er an dem Tag?", "What does he want that day?"),
                         "")

    def test_the_same_text_on_both_sides(self):
        self.assertEqual(outside.wrong_language("fa", "en", "Global Voices Online today", "Global Voices Online today"),
                         "the same text on both sides")


if __name__ == "__main__":
    unittest.main()
