# SPDX-License-Identifier: GPL-3.0-or-later
"""Online dictionaries in the Dictionary door (a0.8.7, lib/onlinedict.py, docs/dictionary.md "Online dictionaries"):
one reader per kind of answer, each site's particulars as data, on INVENTED fixtures in each site's structure (the
live sites are never asked here).  Nothing is asked before a press; an answer is kept on the install and shown from
there; a word the site lacks is said and remembered a day; what cannot be read fails closed with the link; offline
is said at once; the switch off sends nothing; a fetched entry has its own Translate and Gloss."""
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.parse
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
sys.path.insert(0, HERE)

import dictdoor                         # noqa: E402
import dictdoor_harness                 # noqa: E402
import glossing                         # noqa: E402
import lookup                           # noqa: E402
import onlinedict                       # noqa: E402
import texts                            # noqa: E402

# ---------------------------------------------------------------- invented answers, in each site's structure
TDK = json.dumps([{"madde": "kalem", "anlamlarListe": [
    {"anlam": "Yazı yazmaya yarayan uzun araç.", "ozelliklerTek": [{"tam_adi": "isim"}],
     "orneklerListe": [{"ornek": "Kalemini masada unuttu.", "yazar": [{"tam_adi": "Uydurma Yazar"}]}]},
    {"anlam": "Bir işin bölümü.", "orneklerListe": []}]}], ensure_ascii=False)
TDK_NONE = json.dumps({"error": "Sonuç bulunamadı"}, ensure_ascii=False)
TLFI_ENTRY = ("<div id='TLFI_1'><div class='s-header'><h2 class='s-entry'>PLUME</h2><span class='s-pos'>substantif "
              "féminin</span></div><div role='list' class='s-root-structure'><div role='listitem' class='s-structure-item'>"
              "<span class='s-structure-num'>A. —</span> <span class='s-definition'>Instrument inventé pour écrire.</span> "
              "<span class='s-inline-example'><span class='t-i'>Il prit sa plume et écrivit.</span></span>"
              "<div role='list' class='s-structure'><div role='listitem' class='s-structure-item'><span class='s-structure-num'>1."
              "</span> <span class='s-definition'>Sens second inventé.</span></div></div></div></div></div>")
TLFI = ("<!doctype html><html><head><title>Définition de PLUME</title><script>window.__PINIA__=" +
        json.dumps({"payload": {"responses": {"entry:plume::": {"header": {}, "content": [
            {"id": "tlfi", "content": [TLFI_ENTRY]}, {"id": "wiktionnaire", "content": ["<div>autre</div>"]}]}}}}) +
        "</script></head><body></body></html>")
TLFI_NONE = ("<html><head><script>window.__PINIA__=" + json.dumps({"payload": {"responses": {"entry:zzz::": {
    "content": [{"id": "wiktionnaire", "content": ["<div>autre</div>"]}]}}}}) + "</script></head></html>")
DCVB = ('<html><body><p class="body"><span class="title">PLOMA </span><I>f.: </I>cast. <I>pluma.</I><br />I. || <B>1. '
        '</B>Instrument inventat per escriure. <span class="estreta">Prengué la ploma i escriví, </span>Autor Inventat 12. '
        '<span class="bolditalic">Ploma de gall: </span>expressió inventada. <br />|| <B>2. </B>Segon sentit inventat.'
        '</p></body></html>').encode("iso-8859-1")
DCVB_NONE = "<html><body><p>No s'ha trobat cap entrada que coincideixi amb aquesta paraula</p></body></html>".encode("iso-8859-1")
DOHA_LIST = ('<html dir="rtl"><body><div class="dictionary_container"><section class="dictionary_seo-entry ssr-seo-entry">'
             '<h1 class="dictionary_seo-entry__headword">يوجد أكثر من مدخل مطابق: قلم</h1><ul>'
             '<li><a href="/dictionary/%D9%82%D9%8E%D9%84%D9%8E%D9%85">قَلَم</a></li>'
             '<li><a href="/dictionary/%D9%82%D9%8E%D9%84%D9%91%D9%8E%D9%85">قَلَّم</a></li></ul></section></div></body></html>')
DOHA_ENTRY = ('<html dir="rtl"><body><article class="dictionary_seo-entry ssr-seo-entry"><h1 class="dictionary_seo-entry__headword">'
              'قَلَم</h1><p class="dictionary_seo-entry__root"><strong>الجذر:</strong> قلم</p><section class="dictionary_seo-entry__senses">'
              '<ul><li><strong>قبل 100هـ: </strong> القَلَمُ : أَدَاةٌ مُخْتَرَعَةٌ لِلكِتَابَةِ.</li></ul></section>'
              '<section class="dictionary_seo-entry__shawahid"><ul><li> شَاهِدٌ مُخْتَرَعٌ<span> — قَائِلٌ</span></li></ul></section>'
              '</article></body></html>')


class Online(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="odd-")
        self.dicts = os.path.join(self.tmp, "dict")
        dictdoor_harness.fixture(self.dicts)
        self.was = (lookup.DICT_DIR, dictdoor.STORE, onlinedict.STORE, onlinedict.SWITCH, onlinedict.FETCH, texts.STORE)
        texts.STORE = os.path.join(self.tmp, "texts")
        lookup.DICT_DIR = self.dicts
        dictdoor.STORE = os.path.join(self.tmp, "kept")
        onlinedict.STORE = os.path.join(self.tmp, "online")
        onlinedict.SWITCH = os.path.join(self.tmp, "config", "online-dictionaries.json")
        self.asked = []
        self.pages = {}
        onlinedict.FETCH = self.fetch

    def tearDown(self):
        lookup.DICT_DIR, dictdoor.STORE, onlinedict.STORE, onlinedict.SWITCH, onlinedict.FETCH, texts.STORE = self.was
        shutil.rmtree(self.tmp, ignore_errors=True)

    def fetch(self, url):
        self.asked.append(url)
        got = self.pages.get(urllib.parse.unquote(url, encoding="iso-8859-1" if "dcvb" in url else "utf-8"))
        if isinstance(got, Exception):
            raise got
        if got is None:
            return 404, b"", None
        return 200, got if isinstance(got, bytes) else got.encode("utf-8"), "utf-8"

    # ------------------------------------------------------------ the rows
    def test_the_chosen_four_and_dehkhoda_and_no_other(self):
        self.assertEqual({(r["lang"], r["key"]) for r in onlinedict._rows()},
                         {("tr", "tdk"), ("fr", "tlfi"), ("ca", "dcvb"), ("ar", "doha"), ("fa", "dehkhoda")})
        self.assertEqual([r["kind"] for r in onlinedict.rows("fa")], ["capture"], "Dehkhoda is read in your browser")
        self.assertEqual(onlinedict.rows("it"), [])

    def test_nothing_is_asked_before_a_press(self):
        dictdoor.search("it", "casa")
        dictdoor.search("fa", "دست")
        dictdoor.entry("it", dictdoor.search("it", "casa")["entries"][0]["id"])
        self.assertEqual(self.asked, [])

    # ------------------------------------------------------------ one reader per kind
    def test_json_kind(self):
        self.pages["https://sozluk.gov.tr/gts?ara=kalem"] = TDK
        d = onlinedict.ask("tr", "tdk", "kalem")
        self.assertEqual(d["state"], "entry")
        e = d["entries"][0]
        self.assertEqual(e["headword"], "kalem")
        self.assertEqual([s["definition"] for s in e["senses"]], ["Yazı yazmaya yarayan uzun araç.", "Bir işin bölümü."])
        self.assertEqual(e["senses"][0]["examples"], ["Kalemini masada unuttu."])
        self.assertEqual(e["senses"][0]["labels"], ["isim"])
        self.assertEqual(d["source"]["name"], "Güncel Türkçe Sözlük")
        self.assertTrue(d["day"] and d["link"])

    def test_page_kind_with_the_entry_in_a_json_state(self):
        self.pages["https://www.cnrtl.fr/definition/plume"] = TLFI
        d = onlinedict.ask("fr", "tlfi", "plume")
        e = d["entries"][0]
        self.assertEqual((e["headword"], e["pos"]), ("PLUME", "substantif féminin"))
        self.assertEqual([s["definition"] for s in e["senses"]], ["Instrument inventé pour écrire.", "Sens second inventé."])
        self.assertEqual(e["senses"][0]["examples"], ["Il prit sa plume et écrivit."])

    def test_page_kind_cut_at_its_sense_marker(self):
        self.pages["https://dcvb.iec.cat/results.asp?word=ploma"] = DCVB
        e = onlinedict.ask("ca", "dcvb", "ploma")["entries"][0]
        self.assertEqual(e["headword"], "PLOMA")
        self.assertEqual(e["pos"], "f.: cast. pluma")
        self.assertEqual([(s["labels"], s["definition"]) for s in e["senses"]],
                         [([], "Instrument inventat per escriure"), (["Ploma de gall"], "expressió inventada"),
                          ([], "Segon sentit inventat")])
        self.assertEqual(e["senses"][0]["examples"], ["Prengué la ploma i escriví (Autor Inventat 12)"])

    def test_homographs_are_entries_of_their_own_the_spelling_asked_first(self):
        page = ('<html><body><p class="body"><span class="title">1. </span><span class="title">MA </span><I>adj. </I>'
                'Primer sentit inventat.<span class="versaleta"> Etim.: </span>nota inventada.</p>'
                '<p class="body"><span class="title">MÀ </span><I>f.: </I>cast. <I>mano.</I><br />I. || <B>1. </B>'
                'Part inventada del cos.</p></body></html>').encode("iso-8859-1")
        self.pages["https://dcvb.iec.cat/results.asp?word=mà"] = page
        d = onlinedict.ask("ca", "dcvb", "mà")
        self.assertEqual([(e["headword"], e.get("homograph")) for e in d["entries"]], [("MÀ", ""), ("MA", "1")])
        self.assertEqual([s_["definition"] for s_ in d["entries"][1]["senses"]], ["adj. Primer sentit inventat"],
                         "an etymology note read as a sense")
        one = dictdoor.entry("ca", onlinedict.entry_id("ca", "dcvb", "mà", None, 1))
        self.assertEqual(one["headword"], "MA")
        self.assertEqual([s_["definition"] for s_ in one["senses"]], ["adj. Primer sentit inventat"], "two entries merged")

    def test_the_word_is_asked_in_the_sites_own_encoding(self):
        # the DCVB reads ISO-8859-1: mà is m%E0 there; m%C3%A0 (UTF-8) finds nothing, and "no entry" would be wrong
        onlinedict.ask("ca", "dcvb", "mà")
        self.assertEqual(self.asked, ["https://dcvb.iec.cat/results.asp?word=m%E0"])
        self.assertTrue(onlinedict.ask("ca", "dcvb", "mà")["link"].endswith("word=m%E0"))
        onlinedict.ask("tr", "tdk", "göz")
        self.assertEqual(self.asked[-1], "https://sozluk.gov.tr/gts?ara=g%C3%B6z")

    def test_list_kind_one_press_one_match(self):
        self.pages["https://www.dohadictionary.org/dictionary/قلم"] = DOHA_LIST
        d = onlinedict.ask("ar", "doha", "قلم")
        self.assertEqual(d["state"], "list")
        self.assertEqual([x["headword"] for x in d["list"]], ["قَلَم", "قَلَّم"])
        self.assertEqual(len(self.asked), 1, "a list's matches are never fetched by themselves")
        path = d["list"][0]["path"]
        self.pages["https://www.dohadictionary.org" + urllib.parse.unquote(path)] = DOHA_ENTRY
        e = onlinedict.ask("ar", "doha", "قلم", path=path)
        self.assertEqual(len(self.asked), 2)
        self.assertEqual(e["entries"][0]["headword"], "قَلَم")
        self.assertEqual(e["entries"][0]["senses"][0]["labels"], ["قبل 100هـ"])
        self.assertIn("أَدَاةٌ", e["entries"][0]["senses"][0]["definition"])
        self.assertEqual(onlinedict.ask("ar", "doha", "قلم", path="https://elsewhere.example/x")["state"], "unknown")
        self.assertEqual(len(self.asked), 2, "an address that is not the site's own was asked")

    # ------------------------------------------------------------ kept, absent, unreadable, offline, off
    def test_kept_then_fetch_again(self):
        self.pages["https://sozluk.gov.tr/gts?ara=kalem"] = TDK
        onlinedict.ask("tr", "tdk", "kalem")
        again = onlinedict.ask("tr", "tdk", "kalem")
        self.assertTrue(again.get("kept"))
        self.assertEqual(len(self.asked), 1)
        onlinedict.ask("tr", "tdk", "kalem", again=True)
        self.assertEqual(len(self.asked), 2)

    def test_a_word_it_lacks_is_said_and_remembered_a_day(self):
        self.pages["https://sozluk.gov.tr/gts?ara=zzz"] = TDK_NONE
        self.pages["https://www.cnrtl.fr/definition/zzz"] = TLFI_NONE
        self.pages["https://dcvb.iec.cat/results.asp?word=zzz"] = DCVB_NONE
        for code, key in (("tr", "tdk"), ("fr", "tlfi"), ("ca", "dcvb")):
            d = onlinedict.ask(code, key, "zzz")
            self.assertEqual(d["state"], "absent", key)
            self.assertIn("no entry for zzz", d["said"])
        n = len(self.asked)
        self.assertEqual(onlinedict.ask("tr", "tdk", "zzz")["state"], "absent")
        self.assertEqual(len(self.asked), n, "asked again within the day")
        with mock.patch.object(time, "time", lambda: time.monotonic() + 10 ** 10):
            self.assertIsNone(onlinedict.kept("tr", "tdk", "zzz"))

    def test_what_cannot_be_read_fails_closed(self):
        self.pages["https://sozluk.gov.tr/gts?ara=kalem"] = "<html>a changed site</html>"
        self.pages["https://www.dohadictionary.org/dictionary/قلم"] = "<html><body>a changed site</body></html>"
        self.pages["https://dcvb.iec.cat/results.asp?word=kalem"] = b"<html><body><p>a changed site</p></body></html>"
        for code, key in (("tr", "tdk"), ("ar", "doha"), ("ca", "dcvb")):
            d = onlinedict.ask(code, key, "قلم" if code == "ar" else "kalem")
            self.assertEqual(d["state"], "unreadable", key)
            self.assertTrue(d["link"].startswith("https://"))
            self.assertIsNone(onlinedict.kept(code, key, "قلم" if code == "ar" else "kalem"), "a failure was kept")

    def test_offline_is_said_at_once(self):
        self.pages["https://sozluk.gov.tr/gts?ara=kalem"] = urllib.error.URLError("no network")
        t = time.monotonic()
        d = onlinedict.ask("tr", "tdk", "kalem")
        self.assertLess(time.monotonic() - t, 1)
        self.assertEqual(d["state"], "offline")
        self.assertIn("online dictionary, and it cannot be reached now", d["said"])

    def test_switched_off_nothing_leaves(self):
        self.assertTrue(onlinedict.switched_on(), "on by default")
        onlinedict.set_switch(False)
        self.pages["https://sozluk.gov.tr/gts?ara=kalem"] = TDK
        self.assertEqual(onlinedict.ask("tr", "tdk", "kalem")["state"], "off")
        self.assertEqual(self.asked, [])
        onlinedict.set_switch(True)
        self.assertEqual(onlinedict.ask("tr", "tdk", "kalem")["state"], "entry")

    # ------------------------------------------------------------ an entry of its own, with Translate and Gloss
    def test_a_fetched_entry_has_its_page_translate_and_gloss(self):
        self.pages["https://sozluk.gov.tr/gts?ara=kalem"] = TDK
        onlinedict.ask("tr", "tdk", "kalem")
        eid = onlinedict.entry_id("tr", "tdk", "kalem")
        e = dictdoor.entry("tr", eid)
        self.assertEqual(e["headword"], "kalem")
        self.assertTrue(e["source"]["online"])
        self.assertIn("Türk Dil Kurumu", e["source"]["credit"])
        hs = [s["hash"] for s in e["sentences"]]
        self.assertEqual(len(hs), 3)
        self.assertEqual(dictdoor.keep("tr", eid, "en", "translation", {hs[0]: {"text": "A long tool for writing."}}), 1)
        def store(code, gloss, sentences, source, variety=None, again=False):     # the store task, as it writes its records
            for x in sentences:
                texts.keep_sentence(texts.code_of(code), gloss, x, {"chunks": [{"fa": x, "en": "x"}], "by": "parseh",
                                                                    "made": {"levels": ["dictionary"]}}, source)
            return "t"
        with mock.patch.object(texts, "gloss_sentences", store):
            got = dictdoor.gloss("tr", eid, "en")
        self.assertEqual(set(got["gloss"]), set(hs))
        self.assertEqual(len(self.asked), 1, "the entry page, Translate or Gloss asked the site")


if __name__ == "__main__":
    unittest.main()
