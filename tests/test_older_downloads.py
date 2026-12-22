# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT A PARSEH UPDATE LEAVES BEHIND (a0.8.5, the new-collections brief, TODOs/PROMPT-a0.8.5-words-new-collections.md).

The owner updated Parseh instead of installing it afresh, and his Persian-English sentences, fetched on 2026-12-07,
held six collections and no Mizan (a0.8.4): nothing said so, and nothing offered to get it.  Here:

  A. a collection offered after the sentences were fetched is NEW (getcorpus.newly_offered): his exact case, and
     every case that is not new (left out, could not be had, left out in the kept choice, cannot be had here, all
     recorded, the collections off);
  B. a collection, or Tatoeba's own part, fetched by an older Parseh is OLDER (collect.FETCH_RULES,
     getcorpus.TATOEBA_RULES, getcorpus.fetched_older): nothing of today flagged, a lower number flagged, one left
     out never; the number is recorded at the fetch; and the GUARD of each collection's pins against its number;
  C. a dictionary built by older rules says so (getdict.DICT_RULES, lookuppage.older's reason), and a rebuilt
     dictionary makes the pack behind;
  E. Settings -> Reading help's sentences rows credit every source, from the function the licences page reads
     (notices.sentence_credits / collection_credits); and a DEVICE is offered no collection (E4).

    python3 -m unittest tests.test_older_downloads

On test_outside_gone.Built's tree (nothing downloaded) and test_outside_corpus.Case's fake readers.
"""
import hashlib
import json
import os
import sqlite3
import sys
import unittest
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_outside_corpus as OC                                 # noqa: E402
from test_outside_gone import Built                              # noqa: E402
from test_wordpack import FILLER_IT, make_dict                   # noqa: E402
import corpus          # noqa: E402
import getcorpus       # noqa: E402
import lookup          # noqa: E402
import lookuppage      # noqa: E402
import notices         # noqa: E402
import wordjobs        # noqa: E402
import wordspage       # noqa: E402
from outside import collect, covost   # noqa: E402

# HIS INSTALL (2026-12-16, read only): corpus/fa-en.db built 2026-12-07, six collections taken, no leave file
HIS = {"UD_Persian-PerDT": ("UD_Persian-PerDT", 20766), "UD_Persian-Seraji": ("UD_Persian-Seraji", 2599),
       "commonvoice": ("Mozilla Common Voice", 19161), "covost": ("CoVoST 2", 246151),
       "globalvoices": ("Global Voices", 1644), "storybooks": ("African Storybook", 692)}


def his_state(**more):
    st = {k: {"name": n, "state": "taken", "sentences": s, "seconds": 1.0} for k, (n, s) in HIS.items()}
    st.update(more)
    return st


class Tree(Built):
    def setUp(self):
        super().setUp()
        # CoVoST as on his computer: its library there (the suite's Python may lack it)
        p = patch.object(covost, "available", lambda: (True, ""))
        p.start()
        self.addCleanup(p.stop)

    def fa_corpus(self, state, meta=None):
        """Persian-English sentences as his are: Tatoeba's pairs and a recorded `outside` state (and `meta` more)."""
        self.corpus("fa", "en", [("این یک جمله است.", "This is a sentence.")] * 1, solos=[])
        c = sqlite3.connect(corpus.path_for("fa", "en"))
        rows = [("outside", json.dumps(state)), ("built", "2026-12-07")] + list((meta or {}).items())
        c.executemany("INSERT OR REPLACE INTO meta (key, value) VALUES (?,?)", rows)
        c.commit()
        c.close()


class A_New(Tree):
    def test_his_exact_case_mizan_is_new_and_nothing_changed(self):
        self.fa_corpus(his_state())
        self.assertFalse(os.path.exists(getcorpus.choice_path("fa", "en")))
        st = wordspage.corpus_state("fa", "en")
        self.assertFalse(st["changed"])
        news = getcorpus.outside_news("fa", "en")
        self.assertEqual([x["key"] for x in news["new"]], ["mizan"])
        m = news["new"][0]
        self.assertEqual((m["name"], m["licence"], m["kind"]), ("Mizan", "CC BY 4.0", "pairs"))
        self.assertEqual(m["download"], collect.DOWNLOAD[("mizan", "fa")])
        self.assertEqual(m["sentences"], collect.SENTENCES[("mizan", "fa")])
        # and Settings -> Reading help's row carries it
        row = [r for c in lookuppage.corpora() if c["code"] == "fa" for r in c["have"] if r["gloss"] == "en"][0]
        self.assertEqual([x["key"] for x in row["new"]], ["mizan"])

    def test_mizan_left_out_by_you_is_not_new(self):
        self.fa_corpus(his_state(mizan={"name": "Mizan", "state": "left out by you"}))
        self.assertEqual(getcorpus.outside_news("fa", "en")["new"], [])

    def test_mizan_that_could_not_be_had_is_not_new(self):
        self.fa_corpus(his_state(mizan={"name": "Mizan", "state": "could not be had", "why": "HTTP 503"}))
        self.assertEqual(getcorpus.outside_news("fa", "en")["new"], [])
        st = wordspage.corpus_state("fa", "en")
        self.assertEqual([x["state"] for x in st["collections"] if x["key"] == "mizan"], ["could not be had"])

    def test_mizan_in_the_kept_choice_though_never_recorded_is_not_new(self):
        self.fa_corpus(his_state())
        getcorpus.leave_out("fa", "en", ["mizan"])
        self.assertEqual(getcorpus.outside_news("fa", "en")["new"], [])

    def test_one_that_cannot_be_had_here_is_not_new(self):
        state = his_state()
        del state["covost"]
        self.fa_corpus(state, {})
        with patch.object(covost, "available", lambda: (False, "CoVoST 2 is left out: no library")):
            self.assertEqual([x["key"] for x in getcorpus.outside_news("fa", "en")["new"]], ["mizan"])

    def test_all_seven_recorded_nothing_is_new(self):
        self.fa_corpus(his_state(mizan={"name": "Mizan", "state": "taken", "sentences": 9}))
        self.assertEqual(getcorpus.outside_news("fa", "en")["new"], [])

    def test_with_the_collections_off_nothing_is_new(self):
        self.fa_corpus(his_state())
        with patch.object(getcorpus, "OUTSIDE", False):
            self.assertEqual(getcorpus.outside_news("fa", "en")["new"], [])

    def test_newly_offered_by_the_keys_alone(self):
        self.assertEqual([x["key"] for x in getcorpus.newly_offered("fa", "en", set(HIS))], ["mizan"])


class B_Older(Tree):
    def test_his_six_with_no_rules_recorded_are_not_older(self):
        self.fa_corpus(his_state())
        self.assertEqual(getcorpus.outside_news("fa", "en")["older"], [])

    def test_one_recorded_with_rules_0_is_older_by_name(self):
        st = his_state()
        st["globalvoices"]["rules"] = 0
        self.fa_corpus(st)
        self.assertEqual(getcorpus.outside_news("fa", "en")["older"], [{"key": "globalvoices", "name": "Global Voices"}])
        row = [r for c in lookuppage.corpora() if c["code"] == "fa" for r in c["have"] if r["gloss"] == "en"][0]
        self.assertEqual([x["key"] for x in row["older"]], ["globalvoices"])

    def test_tatoebas_rules_0_is_older(self):
        self.fa_corpus(his_state(), {"tatoeba_rules": "0"})
        self.assertEqual(getcorpus.outside_news("fa", "en")["older"], [{"key": "tatoeba", "name": "Tatoeba"}])

    def test_one_left_out_by_you_with_rules_0_is_not_older(self):
        st = his_state()
        st["storybooks"] = {"name": "African Storybook", "state": "left out by you", "rules": 0}
        self.fa_corpus(st)
        self.assertEqual(getcorpus.outside_news("fa", "en")["older"], [])
        # nor one taken then and left out in the kept choice now
        st["storybooks"] = {"name": "African Storybook", "state": "taken", "rules": 0}
        self.fa_corpus(st)
        getcorpus.leave_out("fa", "en", ["storybooks"])
        self.assertEqual(getcorpus.outside_news("fa", "en")["older"], [])


class B_Recorded(OC.Case):
    """The number is written at the fetch: each collection taken or failed, and Tatoeba's part (getcorpus's own build
    on test_outside_corpus's fixtures)."""

    def test_each_collection_and_tatoeba_carry_their_number(self):
        self.build()
        meta = corpus.about("fa", "en")
        self.assertEqual(meta["tatoeba_rules"], str(getcorpus.TATOEBA_RULES))
        state = json.loads(meta["outside"])
        for key, rec in state.items():
            if rec["state"] in ("taken", "could not be had"):
                self.assertEqual(rec.get("rules"), collect.FETCH_RULES.get(key, 1), key)
        self.assertEqual(state["storybooks"]["state"], "could not be had")
        self.assertIn("rules", state["storybooks"])


def fingerprint(pins):
    return hashlib.sha256(json.dumps(pins, sort_keys=True, default=list).encode()).hexdigest()[:16]


def pins():
    """Each collection's pins: what it fetches, as written in its reader."""
    from outside import commonvoice, globalvoices, mizan, storybooks, storyweaver, treebank
    out = {"covost": [covost.COMMIT, covost.OWN, covost.OWN_SHA256, covost.OWN_SIZE, covost.FILES],
           "storybooks": [storybooks.REPOS],
           "storyweaver": [storyweaver.COMMIT, storyweaver.DIGEST],
           "globalvoices": [globalvoices.RELEASE, globalvoices.FILES],
           "mizan": [mizan.RELEASE, mizan.URL, mizan.FILE, mizan.KEEP_FILE],
           "commonvoice": [commonvoice.COMMIT, commonvoice.FILES]}
    for name, t in treebank.TREEBANKS.items():
        out[name] = [treebank.RELEASE, t[3], t[4]]
    out["tatoeba"] = [getcorpus.BASE, getcorpus.USER_LANGUAGES]
    return out


# EACH COLLECTION'S PINS AND THE FETCH NUMBER THEY GO WITH: {key: {rules: fingerprint of its pins}}.  A pin changed
# without raising the number fails; a number raised needs its new line here.
PINNED = {
    "covost": {1: "7baad41c8e5ff969"},
    "storybooks": {1: "70064491beb1eaec"},
    "storyweaver": {1: "7d536716255203ed"},
    "globalvoices": {1: "63b012d7a522b014"},
    "mizan": {1: "1d94c19cc285ef79"},
    "commonvoice": {1: "559118c429eaa3c2"},
    "UD_Persian-PerDT": {1: "1a9956bbfd3f66d1"},
    "UD_Persian-Seraji": {1: "97242775d790203e"},
    "UD_Catalan-AnCora": {1: "fa63b1755573998a"},
    "tatoeba": {1: "a58547319ccaae1f"},
}


class B_Guard(unittest.TestCase):
    def test_every_collection_and_tatoeba_has_a_number_starting_at_1(self):
        self.assertEqual(set(collect.FETCH_RULES), set(pins()) - {"tatoeba"})
        self.assertEqual(set(PINNED), set(pins()))
        self.assertTrue(all(n == 1 for n in collect.FETCH_RULES.values()))
        self.assertEqual(getcorpus.TATOEBA_RULES, 1)

    def test_a_pin_changed_without_raising_the_number_fails(self):
        numbers = dict(collect.FETCH_RULES, tatoeba=getcorpus.TATOEBA_RULES)
        for key, p in sorted(pins().items()):
            n = numbers[key]
            got = fingerprint(p)
            self.assertIn(n, PINNED[key], "%s's fetch number %d has no line in PINNED: add {%d: %r} there"
                          % (key, n, n, got))
            self.assertEqual(got, PINNED[key][n],
                             "%s's pins changed (now %s) but its fetch number is still %d: a change made only at the "
                             "fetch alters what the corpus holds, so RAISE ITS NUMBER (lib/outside/collect.py "
                             "FETCH_RULES, or getcorpus.TATOEBA_RULES for Tatoeba) and add the new line to PINNED"
                             % (key, got, n))


class C_Dictionary(Built):
    def dictionary_with(self, rules=None, index=True):
        make_dict(lookup.path_for("it"), [(1, "forno", "noun", "oven", [])],
                  meta={} if rules is None else {"rules": rules})
        if not index:
            c = sqlite3.connect(lookup.path_for("it"))
            c.execute("DROP INDEX form_entry_ix")
            c.commit()
            c.close()

    def test_with_the_index_and_no_rules_it_is_not_older(self):
        self.dictionary_with()
        self.assertEqual(lookuppage.older("it"), "")

    def test_with_rules_0_it_is_older_by_its_rules(self):
        self.dictionary_with(rules="0")
        self.assertEqual(lookuppage.older("it"), "rules")
        row = [d for d in lookuppage.dictionaries() if d["code"] == "it"][0]
        self.assertEqual((row["older"], row["older_why"]), (True, "rules"))

    def test_without_the_index_it_is_the_index_reason_as_today(self):
        self.dictionary_with(index=False)
        self.assertEqual(lookuppage.older("it"), "index")
        self.assertTrue([d for d in lookuppage.dictionaries() if d["code"] == "it"][0]["older"])

    def test_a_dictionary_built_now_writes_the_rules(self):
        import getdict
        self.assertEqual(getdict.DICT_RULES, 1)
        with open(getdict.__file__, encoding="utf-8") as f:
            src = f.read()
        self.assertIn('("rules", str(rules_for(L.code)))', src)   # DICT_RULES, or the language's own raise (fa 2)

    def test_a_pack_built_before_the_dictionary_was_rebuilt_is_behind(self):
        self.corpus("it", "en", [("Il forno è caldo adesso.", "The oven is hot now.")] + FILLER_IT, solos=[])
        self.dictionary_with()
        self.build()
        self.assertEqual(wordjobs.pack_state("it", "en")["state"], "current")
        # rebuilt: a new file, another day's `built`
        os.unlink(lookup.path_for("it"))
        make_dict(lookup.path_for("it"), [(1, "forno", "noun", "oven", [])], meta={"built": "2026-12-20", "rules": "1"})
        st = wordjobs.pack_state("it", "en")
        self.assertEqual(st["state"], "behind")
        self.assertIn("dictionary", st["why"])


class D1_Pictures(unittest.TestCase):
    """D1: a pack built again names pictograms a "Pictures for Words only" install lacks: the pair page offers the
    missing ones, counted, as it offers all of them where none is here (wordspage.pictures_for_pack)."""

    def setUp(self):
        import tempfile
        import getarasaac
        import wordpack
        self.tmp = tempfile.mkdtemp(prefix="d1-")
        self.addCleanup(__import__("shutil").rmtree, self.tmp, True)
        for p in (patch.object(getarasaac, "ARASAAC_DIR", os.path.join(self.tmp, "arasaac")),
                  patch.object(wordpack, "CORPUS_DIR", os.path.join(self.tmp, "corpus"))):
            p.start()
            self.addCleanup(p.stop)
        os.makedirs(getarasaac.pictures_dir())
        os.makedirs(wordpack.CORPUS_DIR)
        self.ga, self.wp = getarasaac, wordpack

    def pack(self, pids):
        path = os.path.join(self.wp.CORPUS_DIR, "fa-en.words.db")
        if os.path.exists(path):
            os.remove(path)
        c = sqlite3.connect(path)
        c.execute("CREATE TABLE meta(key, value)")
        c.execute("CREATE TABLE pict(pid)")
        c.execute("INSERT INTO meta VALUES ('format', ?)", (str(self.wp.PACK_FORMAT),))
        c.executemany("INSERT INTO pict VALUES (?)", [(i,) for i in pids])
        c.commit()
        c.close()

    def here(self, pids):
        for i in pids:
            with open(self.ga.picture_path(i), "wb") as f:
                f.write(b"png")

    def test_all_here_offers_nothing(self):
        self.pack([101, 102, 103])
        self.here([101, 102, 103])
        self.assertIsNone(wordspage.pictures_for_pack({"pictograms": True}))

    def test_a_rebuilt_pack_offers_the_missing_ones(self):
        self.pack([101, 102, 103])
        self.here([101, 102, 103])
        self.pack([101, 102, 103, 104, 105])               # built again with more sentences: two new pictured words
        got = wordspage.pictures_for_pack({"pictograms": True})
        self.assertIsNotNone(got, "the pair page offers nothing for the two new words' pictures")
        self.assertEqual((got["ids"], got["missing"]), (5, 2))
        self.assertEqual(got["plan"]["download"], 2 * self.ga.MEASURED["png"][self.ga.DEFAULT_RESOLUTION])

    def test_none_here_offers_them_all_as_before(self):
        self.pack([101, 102])
        got = wordspage.pictures_for_pack({"pictograms": True})
        self.assertEqual((got["ids"], got["missing"]), (2, 2))


class E_Credit(Tree):
    def test_his_six_are_credited_each_with_its_licence_tatoeba_first(self):
        self.fa_corpus(his_state())
        got = notices.sentence_credits("fa", "en")
        self.assertEqual(got[0]["key"], "tatoeba")
        self.assertEqual((got[0]["name"], got[0]["licence"]), (getcorpus.SOURCE, getcorpus.LICENCE))
        self.assertEqual({c["key"] for c in got[1:]}, set(HIS))
        lic = {c["key"]: c["licence"] for c in notices.collection_credits()}
        for c in got[1:]:
            self.assertEqual(c["licence"], lic[c["key"]])
            self.assertTrue(c["licence_html"])
        self.assertNotIn("mizan", [c["key"] for c in got])

    def test_mizan_taken_carries_its_citation(self):
        self.fa_corpus(his_state(mizan={"name": "Mizan", "state": "taken", "sentences": 9}))
        miz = [c for c in notices.sentence_credits("fa", "en") if c["key"] == "mizan"][0]
        self.assertIn("Kashefi", miz["cite"])

    def test_a_pair_not_yet_got_credits_what_its_kept_choice_ticks(self):
        getcorpus.leave_out("fa", "en", ["globalvoices"])
        keys = [c["key"] for c in notices.sentence_credits("fa", "en")]
        self.assertEqual(keys[0], "tatoeba")
        self.assertIn("mizan", keys)
        self.assertNotIn("globalvoices", keys)

    def test_the_rows_and_the_licences_page_read_one_function(self):
        self.fa_corpus(his_state(mizan={"name": "Mizan", "state": "taken", "sentences": 9}))
        view = lookuppage.view({})
        self.assertEqual(view["corpus_credits"]["fa-en"], notices.sentence_credits("fa", "en"))
        page = notices.outside_collections()
        for c in notices.collection_credits():
            self.assertIn(notices.esc(c["name"]), page)
            self.assertIn(c["what"], page)
            self.assertIn(notices.licence_link(c["licence"]), page)
        for c in view["corpus_credits"]["fa-en"][1:]:
            self.assertIn(notices.esc(c["name"]), page, c)
            if c["cite"]:
                self.assertIn(notices.esc(c["cite"]), page)

    def test_the_facts_count_every_part(self):
        self.fa_corpus(his_state())
        row = [r for c in lookuppage.corpora() if c["code"] == "fa" for r in c["have"] if r["gloss"] == "en"][0]
        self.assertEqual(row["parts"][0]["key"], "tatoeba")
        self.assertEqual({p["key"] for p in row["parts"][1:]}, set(HIS))
        self.assertEqual(row["total"], sum(p["n"] for p in row["parts"] if p["kind"] == "pairs"))


class E_Device(OC.Case):
    """E4: nothing on a device reads the collections from outside Tatoeba (only lib/wordpack.py's build does, and a
    device builds none), so a device is offered none, says why in one line, and fetches none."""

    def setUp(self):
        super().setUp()
        import syncpacks
        p = patch.object(syncpacks, "is_device", lambda: True)
        p.start()
        self.addCleanup(p.stop)

    def test_a_device_is_offered_none_and_fetches_none(self):
        self.assertEqual(getcorpus.collections_for("fa", "en"), [])
        plan = getcorpus.plan("fa", "en", probe=False)
        self.assertEqual(plan["collections"], [])
        self.assertTrue(plan.get("collections_note"))
        self.build()
        self.assertEqual(self.asked, [], "a device asked for collections")
        self.assertEqual(json.loads(corpus.about("fa", "en")["outside"]), {})
        self.assertEqual(getcorpus.newly_offered("fa", "en", set()), [])


if __name__ == "__main__":
    unittest.main()
