# SPDX-License-Identifier: GPL-3.0-or-later
"""Dehkhoda in the Dictionary door (a0.8.7, docs/dictionary.md "Dehkhoda: the seam"): a dictionary read in the
person's own browser.  The server never asks the site; the extension or the app hands over the page the person
opened, in ONE capture shape; the door checks it before keeping anything, reads it with one reader, and keeps it
on the install like every online answer.  Fixtures are INVENTED, in the structure of the site's pages."""
import json
import os
import shutil
import sys
import tempfile
import unittest
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))

import dictdoor                         # noqa: E402
import dictdoor_harness                 # noqa: E402
import lookup                           # noqa: E402
import onlinedict                       # noqa: E402

WORD = "قلمک"                           # an invented word
URL = "https://dehkhoda.ut.ac.ir/en/dictionary/" + urllib.parse.quote(WORD)
DH = "لغت‌نامۀ دهخدا"


def block(key, body, dictionary=DH, pron="[ قَ لَ مَ ]", pos="اِ مصغر"):
    return {"key": key, "dictionary": dictionary, "headword": WORD, "pron": pron, "source": "لغت‌نامه دهخدا",
            "pos": pos, "body": body}


def capture(blocks=None, state="entry", word=WORD, url=URL, summary=None):
    c = {"state": state, "source": "dehkhoda", "word": word, "url": url, "content": None}
    if state == "entry":
        c["content"] = {"summary": summary, "blocks": blocks or []}
    return c


ONE = capture([block("900001", "[ قَ لَ مَ ] (اِ مصغر) قلمی خرد که بدان نویسند. (فرهنگ ساختگی). || "
                              "نامی ساختگی برای گیاهی. (یادداشت ساختگی). || هر چیز باریک و دراز.")],
              summary={"shown": 1, "total": 1})


class Handler:
    """Just what dictdoor._api reads and answers through."""
    def __init__(self, body):
        self.path, self.body, self.out = "/dictionary/api/captured", body, None

    def _json_body(self):
        return self.body

    def send_json(self, d, status=200):
        self.out = (status, d)

    def _method_not_allowed(self):
        self.out = (405, None)


class Capture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="odc-")
        self.dicts = os.path.join(self.tmp, "dict")
        dictdoor_harness.fixture(self.dicts)
        self.was = (lookup.DICT_DIR, dictdoor.STORE, onlinedict.STORE, onlinedict.SWITCH, onlinedict.FETCH)
        lookup.DICT_DIR = self.dicts
        dictdoor.STORE = os.path.join(self.tmp, "kept")
        onlinedict.STORE = os.path.join(self.tmp, "online")
        onlinedict.SWITCH = os.path.join(self.tmp, "config", "online-dictionaries.json")
        self.asked = []
        onlinedict.FETCH = lambda url: self.asked.append(url) or (500, b"", None)

    def tearDown(self):
        lookup.DICT_DIR, dictdoor.STORE, onlinedict.STORE, onlinedict.SWITCH, onlinedict.FETCH = self.was
        shutil.rmtree(self.tmp, ignore_errors=True)

    def post(self, body):
        h = Handler(body)
        dictdoor._api(h, "POST", "captured", lambda: set())
        return h.out

    def test_the_row_is_read_in_the_persons_browser_never_asked(self):
        r = onlinedict.row("fa", "dehkhoda")
        self.assertIsNotNone(r, "no Dehkhoda row")
        self.assertEqual(r["kind"], "capture")
        self.assertEqual(r["page"], "https://dehkhoda.ut.ac.ir/en/dictionary/{word}")
        d = onlinedict.ask("fa", "dehkhoda", WORD)
        self.assertEqual(self.asked, [], "the server asked Dehkhoda")
        self.assertNotIn(d["state"], ("entry", "absent", "list"))

    def test_a_capture_is_read_kept_and_an_entry_of_its_own(self):
        status, d = self.post({"lang": "fa", "key": "dehkhoda", "capture": ONE})
        self.assertEqual(status, 200)
        self.assertEqual(d["state"], "entry", d)
        self.assertEqual(self.asked, [])
        e = d["entries"][0]
        self.assertEqual(e["headword"], WORD)
        self.assertEqual(e["pos"], "اِ مصغر")
        self.assertEqual([s["definition"] for s in e["senses"]],
                         ["قلمی خرد که بدان نویسند. (فرهنگ ساختگی)", "نامی ساختگی برای گیاهی. (یادداشت ساختگی)",
                          "هر چیز باریک و دراز"], "the senses not split at || or the repeated [pron] (pos) kept")
        self.assertEqual(d["via"], "your browser")
        self.assertEqual(d["link"], URL)
        self.assertEqual(d["ids"], ["online.dehkhoda:" + WORD])
        self.assertEqual(onlinedict.kept("fa", "dehkhoda", WORD)["state"], "entry", "not kept")
        x = dictdoor.entry("fa", d["ids"][0])
        self.assertEqual(x["source"]["name"], "لغت‌نامهٔ دهخدا (online)")
        self.assertEqual(len(x["senses"]), 3)
        self.assertEqual(x["source"]["via"], "your browser", "the entry page would say 'asked'")

    def test_an_entry_read_in_the_app_says_so(self):
        for by, via in (("app", "the app"), ("ext", "your browser"), ("<b>", "your browser")):
            _status, d = self.post({"lang": "fa", "key": "dehkhoda", "capture": ONE, "by": by})
            self.assertEqual((d["state"], d["via"]), ("entry", via))
            self.assertEqual(dictdoor.entry("fa", d["ids"][0])["source"]["via"], via)

    def test_a_senses_opening_run_first_its_citations_on_request(self):
        # the coordinator, 12-26 (the proposal from Dehkhoda's ساختن): a row whose senses open with a run of short
        # items followed by citations (its senses_open, data) gives each sense its run as the definition and the rest
        # as its citations, which Translate and Gloss take only on request.  Invented text, never Dehkhoda's.
        body = ("[ قَ لَ مَ ] (اِ مصغر) خامه. کلک. نی کلک. چیزی ساختگی که شاعری ساختگی در بیتی ساختگی گفته "
                "است و بس. شاعرساختگی. || هر چیز باریک و دراز.")
        status, d = self.post({"lang": "fa", "key": "dehkhoda", "capture": capture([block("900002", body)])})
        self.assertEqual(status, 200)
        x = dictdoor.entry("fa", d["ids"][0], "en")
        self.assertEqual([(s["definition"], s["citations"]) for s in x["senses"]],
                         [("خامه. کلک. نی کلک.", "چیزی ساختگی که شاعری ساختگی در بیتی ساختگی گفته است و بس. شاعرساختگی"),
                          ("هر چیز باریک و دراز", "")])
        self.assertEqual([(s["key"], bool(s.get("cite"))) for s in x["sentences"]],
                         [("s1", False), ("s1.c", True), ("s2", False)])
        self.assertEqual([s["key"] for s in dictdoor._work(x, "fa", "en")], ["s1", "s2"])
        self.assertEqual([s["key"] for s in dictdoor._work(x, "fa", "en", cites=True)], ["s1", "s1.c", "s2"])
        self.assertEqual([s["key"] for s in dictdoor._work(x, "fa", "en", keys=["s1.c"])], ["s1.c"])

    def test_the_opening_run_is_cut_only_before_a_citation(self):
        rule = onlinedict.row("fa", "dehkhoda")["senses_open"]
        cut = onlinedict.opening_run
        self.assertEqual(cut("الف. ب پ. ت ث ج.", rule), ("الف. ب پ. ت ث ج.", ""), "no citation: whole")
        self.assertEqual(cut("یک دو سه چهار پنج. الف. " + "واژه " * 9 + "تمام.", rule)[1], "", "no run: whole")
        self.assertEqual(cut("الف. ب. " + "واژه " * 9 + "تمام.", rule), ("الف. ب.", ("واژه " * 9 + "تمام.")))
        self.assertEqual(cut("الف. ب.", None), ("الف. ب.", ""))
        import json
        with open(os.path.join(os.path.dirname(HERE), "lib", "onlinedicts.json"), encoding="utf-8") as f:
            rows = json.load(f)["dicts"]
        for r in rows:                                                  # the data, per row: Dehkhoda's alone
            self.assertEqual(bool(r.get("senses_open")), r["key"] == "dehkhoda", r["key"])

    def test_homographs_and_other_dictionaries(self):
        c = capture([block("1", "معنی یکم ساختگی."), block("2", "معنی دوم ساختگی."),
                     block("3", "از فرهنگی دیگر.", dictionary="فرهنگ ساختگی دیگر")], summary={"shown": 3, "total": 7})
        d = onlinedict.captured("fa", "dehkhoda", c)
        self.assertEqual([(e["homograph"], e["senses"][0]["definition"]) for e in d["entries"]],
                         [("1", "معنی یکم ساختگی"), ("2", "معنی دوم ساختگی")])
        self.assertEqual(d["others"], 1, "another dictionary's block was read as Dehkhoda's")
        self.assertEqual(d["more"], 4)
        two = dictdoor.entry("fa", onlinedict.entry_id("fa", "dehkhoda", WORD, None, 1))
        self.assertEqual([s["definition"] for s in two["senses"]], ["معنی دوم ساختگی"], "two entries merged")

    def test_no_entry_is_said_and_kept_a_day(self):
        d = onlinedict.captured("fa", "dehkhoda", capture(state="absent"))
        self.assertEqual(d["state"], "absent")
        self.assertIn("has no entry for", d["said"])
        self.assertEqual(onlinedict.kept("fa", "dehkhoda", WORD)["state"], "absent")

    def test_what_fails_a_check_is_unreadable_and_nothing_is_kept(self):
        bad = {
            "another site": capture(ONE["content"]["blocks"], url="https://example.org/en/dictionary/" + urllib.parse.quote(WORD)),
            "another word's page": capture(ONE["content"]["blocks"], url=URL.rsplit("/", 1)[0] + "/" + urllib.parse.quote("قلم")),
            "a query on it": capture(ONE["content"]["blocks"], url=URL + "?x=1"),
            "another source": dict(ONE, source="tdk"),
            "a state not known": dict(ONE, state="maybe"),
            "absent with content": dict(ONE, state="absent"),
            "markup in a field": capture([dict(block("1", "x"), body=["not", "a string"])]),
            "too many blocks": capture([block(str(i), "معنی.") for i in range(101)]),
            "too big": capture([block("1", "ا" * 200001)]),
            "no blocks": capture([]),
            "not an object": "a string",
        }
        for why, c in bad.items():
            d = onlinedict.captured("fa", "dehkhoda", c)
            self.assertEqual(d["state"], "unreadable", why)
            self.assertIsNone(onlinedict.kept("fa", "dehkhoda", WORD), "kept: " + why)
        status, d = self.post({"lang": "fa", "key": "tdk", "capture": ONE})
        self.assertNotIn(d["state"], ("entry", "absent"), "a capture taken for a row that is asked by the server")

    def test_a_capture_shortened_by_the_capturer_says_so(self):
        c = capture([block("1", "معنی یکم ساختگی."), block("2", "معنی دوم ساختگی.")])
        c["truncated"] = {"kept": 2, "of": 9}
        d = onlinedict.captured("fa", "dehkhoda", c)
        self.assertEqual(d["state"], "entry", d)
        self.assertEqual(d["truncated"], {"kept": 2, "of": 9})
        self.assertEqual(onlinedict.kept("fa", "dehkhoda", WORD)["truncated"], {"kept": 2, "of": 9})
        for bad in ({"kept": 3, "of": 9}, {"kept": 2, "of": 2}, {"kept": "2", "of": 9}, [2, 9]):
            c["truncated"] = bad
            self.assertEqual(onlinedict.captured("fa", "dehkhoda", c)["state"], "unreadable", bad)

    def test_unreadable_from_the_capturer_is_said_and_nothing_kept(self):
        d = onlinedict.captured("fa", "dehkhoda", {"state": "unreadable", "source": "dehkhoda", "word": WORD,
                                                   "url": URL, "content": None})
        self.assertEqual(d["state"], "unreadable")
        self.assertIn("too long", d["said"])
        self.assertIsNone(onlinedict.kept("fa", "dehkhoda", WORD))

    def test_switched_off_nothing_is_kept(self):
        onlinedict.set_switch(False)
        d = onlinedict.captured("fa", "dehkhoda", ONE)
        self.assertEqual(d["state"], "off")
        self.assertIsNone(onlinedict.kept("fa", "dehkhoda", WORD))

    def test_the_door_lists_the_row_with_the_extension_offer(self):
        h = Handler({})
        h.path = "/dictionary/api/online?lang=fa&q=" + urllib.parse.quote(WORD)
        dictdoor._api(h, "GET", "online", lambda: set())
        status, d = h.out
        self.assertEqual([(r["key"], r["kind"], r.get("page")) for r in d["rows"]],
                         [("dehkhoda", "capture", "https://dehkhoda.ut.ac.ir/en/dictionary/{word}")],
                         "the page needs the word's address to open it")
        self.assertIn("link_xpi", d)
        self.assertEqual(self.asked, [])


if __name__ == "__main__":
    unittest.main()
