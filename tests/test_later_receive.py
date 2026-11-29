# SPDX-License-Identifier: GPL-3.0-or-later
"""Review later receives entries from other apps (a0.7.1, docs/later-exchange.md).

    python3 -m unittest tests/test_later_receive.py

  * THE FORMAT, rule by rule (lib/later.py read_exchange): the fixtures of
    tests/fixtures/later-exchange/ and every refusal in its words; unknown
    fields ignored; what is only too long cut; the wrong type refused.
  * THE ID RULE: the same entry twice is one flag; the same key with a new
    meaning replaces it; two senders never collide; the formula itself.
  * A REMOVED FLAG REVIVED by a re-send; ALL OR NOTHING per file.
  * THE INBOX (take_inbox): a .part ignored, a file taken and deleted, one
    refused moved aside with its words, the 30 days, the cap of 200, dismiss;
    appmode.inbox() itself.
  * THE DOORS through the real server: POST /__later/receive's codes (200,
    400, 413, 415, 405), another site refused, the inbox doors (404 without
    one), the page and the hub taking the inbox.
  * SYNC (tests/syncfake.py): an outside flag between two a0.7.1 installs
    both ways, and through an install whose lib/later.py is a0.7.0's
    (tests/fixtures/later-exchange/later_a070.py), which refuses the kind:
    the sync does not fail, the flag is kept unseen there and handed on whole.

Nothing here writes the checkout's config/: prefs.STORE points into a
temporary folder.  The senders are made up (org.example.*).
"""
import hashlib
import http.client
import importlib.util
import json
import os
import socket
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
for p in ("markdown/exlex", "markdown/app", "lib", "youtube/lib", "tests", "."):
    sys.path.insert(0, str(ROOT / p))
import appmode                                                 # noqa: E402
import later                                                   # noqa: E402
import prefs                                                   # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "later-exchange"
SAMPLE = (FIX / "sample.parseh-later.json").read_bytes()
SRC = {"id": "org.example.reader", "name": "Example Reader", "link": "https://example.org/reader"}


def doc(entries=None, **top):
    d = {"format": "parseh-later", "version": 1, "source": dict(SRC),
         "entries": entries if entries is not None else [{"lang": "fa", "glossLang": "en", "text": "سلام", "en": "hello"}]}
    d.update(top)
    return json.dumps(d, ensure_ascii=False).encode("utf-8")


def too_big():
    """A file of 2 MB and one byte, otherwise a sound one."""
    head = doc([{"lang": "it", "text": "parola", "en": ""}])
    pad = later.MAX_FILE + 1 - len(head)
    data = head[:-1] + b" " * pad + head[-1:]
    assert len(data) == later.MAX_FILE + 1
    return data


class Scratch(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.tmp = Path(self._td.name)
        p = patch.object(prefs, "STORE", str(self.tmp / "config" / "prefs.json"))
        p.start()
        self.addCleanup(p.stop)

    def refused(self, data, words):
        before = later.all_of(tombstones=True)
        with self.assertRaises(ValueError) as cm:
            later.receive(data, "t")
        self.assertIn(words, str(cm.exception))
        self.assertEqual(later.all_of(tombstones=True), before, "a refused file changes nothing")
        return str(cm.exception)


# ------------------------------------------------------------------ the format
class Format(Scratch):
    def test_the_sample_lands_as_outside_flags_grouped_by_the_sender(self):
        got = later.receive(SAMPLE, "Linux computer · Chrome")
        self.assertEqual((got["ok"], got["source"], got["added"], got["ignored"], got["live"]),
                         (True, {"id": "org.example.reader", "name": "Example Reader"}, 5, 0, 5))
        flags = later.all_of()
        self.assertEqual([f["id"] for f in flags], got["ids"], "the file's order, the first the newest")
        first = flags[0]
        self.assertEqual({k: first[k] for k in ("kind", "ref", "lang", "glossLang", "title", "by", "text", "en", "sentenceEn")},
                         {"kind": "outside", "ref": "@org.example.reader", "lang": "fa", "glossLang": "en",
                          "title": "Example Reader", "by": "Linux computer · Chrome", "text": "لبخند زدن",
                          "en": "to smile", "sentenceEn": "When I saw her, she smiled."})
        self.assertEqual(first["where"], {"group": "Tuesday's conversation", "link": "exreader://item/118",
                                          "source": "https://example.org/reader"})
        self.assertLessEqual(abs(first["at"] - time.time()), 5, "stamped with the moment it was received")
        c = later.counts()
        self.assertEqual(c["total"], 5)
        self.assertEqual([(r["ref"], r["kind"], r["title"], r["n"]) for r in c["counts"]],
                         [("@org.example.reader", "outside", "Example Reader", 5)])
        per, total = later.by_language()
        self.assertEqual((per, total), ({"fa": 3, "it": 2}, 5))
        self.assertEqual(len(later.all_of("@org.example.reader")), 5)

    def test_every_refused_fixture_is_refused_in_its_words(self):
        for name, words in (("refused-wrong-format", "not a Review later file"),
                            ("refused-version-2", "made for a newer Parseh (version 2); this one reads version 1"),
                            ("refused-bad-source-id", "source.id"),
                            ("refused-entry-3-no-text", "entry 3: an entry has the text to review"),
                            ("refused-1001-entries", "1001 entries; a Review later file holds at most 1000")):
            with self.subTest(name):
                self.refused((FIX / (name + ".parseh-later.json")).read_bytes(), words)
        self.refused(too_big(), "at most 2 MB")
        self.assertEqual(later.all_of(tombstones=True), [])

    def test_the_top_level_rules(self):
        self.refused(b"not json", "not JSON")
        self.refused("[1]".encode(), "not a Review later file")
        self.refused(b"\xff\xfe{}", "not JSON in UTF-8")
        for v in ("1", 1.0, True, None):
            self.refused(doc(version=v), "version is a whole number")
        self.refused(doc(version=0), "version 0 is not one Parseh reads")
        self.refused(doc(source="org.example.reader"), "which app sent it")
        for sid in ("Org.example", "example", "org..example", "org.example.", "1org.example", "org.ex-ample",
                    "org." + "a" * 100, 7):
            self.refused(doc(source=dict(SRC, id=sid)), "source.id")
        self.refused(doc(source={"id": "org.example.reader"}), "source: the sending app has a name")
        self.refused(doc(source=dict(SRC, name="   ")), "source: the sending app has a name")
        self.refused(doc(source=dict(SRC, name=5)), "source: name is text")
        self.refused(doc(entries=[]), "no entries")
        self.refused(doc(entries={"text": "x"}), "no entries")
        # a sound file with a BOM, and the longest id allowed
        later.receive(b"\xef\xbb\xbf" + doc(), "t")
        later.receive(doc(source=dict(SRC, id="o." + "a" * 98)), "t")
        self.assertEqual(len(later.all_of()), 2)

    def test_the_entry_rules(self):
        base = {"lang": "fa", "text": "سلام"}
        for change, words in (({"text": ""}, "entry 1: an entry has the text to review"),
                              ({"text": " \t\n "}, "an entry has the text to review"),
                              ({"text": 5}, "text is text"),
                              ({"lang": ""}, "says the language of its text"),
                              ({"lang": "f a"}, "says the language"),
                              ({"glossLang": "e n"}, "glossLang"),
                              ({"glossLang": 3}, "glossLang"),
                              ({"key": ""}, "key is 1 to 120"),
                              ({"key": "a b"}, "key is 1 to 120"),
                              ({"key": "k" * 121}, "key is 1 to 120"),
                              ({"key": 7}, "key is 1 to 120"),
                              ({"en": ["to smile"]}, "en is text"),
                              ({"sentenceEn": {"x": 1}}, "sentenceEn is text"),
                              ({"group": True}, "group is text"),
                              ({"link": 1}, "link is text")):
            with self.subTest(change):
                self.refused(doc([dict(base), dict(base, **change)]) if "entry 1" not in words
                             else doc([dict(base, **change)]), words)
        self.refused(doc([base, base, "an entry"]), "entry 3: an entry is an object")
        # absent and null are the same; an empty glossLang is unsaid; a key of every allowed sign
        got = later.receive(doc([dict(base, en=None, glossLang="", key="A-z0._:@%+=~/9")]), "t")
        self.assertEqual(got["added"], 1)
        self.assertEqual((later.all_of()[0]["en"], later.all_of()[0]["glossLang"]), ("", ""))
        # a code the registry does not hold is kept as the code
        later.receive(doc([dict(base, lang="xx-test")]), "t")
        self.assertIn("xx-test", later.by_language()[0])

    def test_unknown_fields_are_ignored_too_long_is_cut_and_control_characters_go(self):
        e = {"lang": "it", "text": "a\x00b  c\x1f" + "x" * 700, "tr": "t" * 700, "en": "e" * 700, "kana": "k" * 700,
             "voc": "one\n\n  two  \n" + "v" * 1300, "sentence": "s\nt" + "s" * 900, "sentenceEn": "line one\nline two" + "y" * 900,
             "group": "g" * 400, "link": "https://example.org/" + "l" * 700, "extra": {"nested": [1, 2]}}
        got = later.receive(doc([e], future={"x": 1}, source=dict(SRC, extra=1, link="https://e.org/" + "z" * 700)), "t")
        self.assertEqual(got["added"], 1)
        f = later.all_of()[0]
        self.assertTrue(f["text"].startswith("ab c"))
        self.assertEqual(len(f["text"]), 600)
        for k, n in (("tr", 600), ("en", 600), ("kana", 600), ("voc", 1200), ("sentence", 800), ("sentenceEn", 800)):
            self.assertEqual(len(f[k]), n, k)
        self.assertTrue(f["voc"].startswith("one\ntwo\n"), "the lines are kept, the empty ones go")
        self.assertTrue(f["sentenceEn"].startswith("line one\nline two"))
        self.assertEqual(len(f["where"]["group"]), 300)
        self.assertEqual(len(f["where"]["link"]), 600)
        self.assertEqual(len(f["where"]["source"]), 600)
        self.assertNotIn("extra", f)

    def test_a_long_name_is_cut_to_60(self):
        later.receive(doc(source=dict(SRC, name="N" * 80)), "t")
        self.assertEqual(later.all_of()[0]["title"], "N" * 60)


# ------------------------------------------------------------------ the id rule
class Identity(Scratch):
    def test_the_formula(self):
        later.receive(doc([{"key": "word-118", "lang": "fa", "text": "x"}, {"lang": "fa", "text": "لبخند  زدن", "en": " to smile "}]), "t")
        ids = {f["id"] for f in later.all_of()}
        want_k = hashlib.sha256("org.example.reader\nk:word-118".encode()).hexdigest()[:16]
        want_t = hashlib.sha256("org.example.reader\nt:fa\nلبخند زدن\nto smile".encode()).hexdigest()[:16]
        self.assertEqual(ids, {"later:outside:@org.example.reader:" + want_k, "later:outside:@org.example.reader:" + want_t})

    def test_the_same_entry_twice_is_one_flag(self):
        e = {"lang": "fa", "text": "سلام", "en": "hello"}
        got = later.receive(doc([e, dict(e, text="  سلام ")]), "t")
        self.assertEqual((got["added"], got["ignored"], len(got["ids"])), (1, 1, 1))
        again = later.receive(doc([e]), "t")
        self.assertEqual((again["added"], again["ignored"]), (0, 1), "already listed word for word: nothing to do")
        self.assertEqual(len(later.all_of()), 1)
        # the same text with another meaning, and no key, is another flag
        later.receive(doc([dict(e, en="hi")]), "t")
        self.assertEqual(len(later.all_of()), 2)

    def test_the_same_key_with_a_new_meaning_replaces_it(self):
        later.receive(doc([{"key": "w1", "lang": "fa", "text": "سلام", "en": "hello"}]), "t")
        [old] = later.all_of()
        time.sleep(0.01)
        got = later.receive(doc([{"key": "w1", "lang": "fa", "text": "سلام", "en": "hi there"}]), "t")
        self.assertEqual(got["added"], 1)
        [new] = later.all_of()
        self.assertEqual((new["id"], new["en"]), (old["id"], "hi there"))
        self.assertGreater(new["at"], old["at"])

    def test_two_senders_never_collide(self):
        later.receive(SAMPLE, "t")
        later.receive((FIX / "other-sender.parseh-later.json").read_bytes(), "t")
        flags = later.all_of()
        self.assertEqual(len(flags), 6)
        same = [f for f in flags if f["text"] == "لبخند زدن"]
        self.assertEqual(len({f["id"] for f in same}), 2)
        self.assertEqual({f["ref"] for f in same}, {"@org.example.reader", "@org.example.notes"})
        self.assertEqual(len(later.counts()["counts"]), 2)

    def test_a_removed_flag_is_revived_by_a_resend(self):
        got = later.receive(SAMPLE, "t")
        rid = got["ids"][0]
        later.apply_ops([{"op": "remove", "id": rid, "at": time.time()}])
        self.assertNotIn(rid, [f["id"] for f in later.all_of()])
        self.assertIn(rid, [f["id"] for f in later.all_of(tombstones=True) if "gone" in f])
        time.sleep(0.01)
        again = later.receive(SAMPLE, "t")
        self.assertEqual(again["added"], 1)
        self.assertIn(rid, [f["id"] for f in later.all_of()])

    def test_all_or_nothing(self):
        good = {"lang": "fa", "text": "سلام"}
        self.refused(doc([good] * 4 + [{"lang": "fa"}]), "entry 5")
        self.assertEqual(later.all_of(tombstones=True), [])

    def test_an_outside_flag_is_kept_like_the_others(self):
        later.receive(SAMPLE, "t")
        for f in later.all_of():
            self.assertEqual(later.clean_record(f), dict(f), "what is kept is a sound flag")
        self.assertEqual(later.check_ref("@org.example.reader"), "@org.example.reader")
        with self.assertRaises(ValueError):
            later.check_ref("@org.example.reader", "book")
        with self.assertRaises(ValueError):
            later.clean_record(dict(later.all_of()[0], ref="@org.example.notes"))
        # a book's flag gains sentenceEn, empty unless given
        b = {"id": "later:book:/books/english/mini-en/reader/:1.1-1:0:h", "kind": "book",
             "ref": "/books/english/mini-en/reader/", "text": "wound", "at": time.time()}
        self.assertEqual(later.clean_record(b)["sentenceEn"], "")
        self.assertEqual(later.clean_record(dict(b, sentenceEn="a\n b"))["sentenceEn"], "a\nb")


# ------------------------------------------------------------------ the inbox
class Inbox(Scratch):
    def setUp(self):
        super().setUp()
        self.box = self.tmp / "inbox"
        self.box.mkdir()

    def put(self, name, data, age=0):
        p = self.box / name
        p.write_bytes(data)
        if age:
            t = time.time() - age
            os.utime(p, (t, t))
        return p

    def test_taken_refused_and_part_ignored(self):
        self.put("b.parseh-later.json", SAMPLE, age=10)
        self.put("a.parseh-later.json", (FIX / "refused-version-2.parseh-later.json").read_bytes(), age=20)
        self.put("c.parseh-later.json.part", SAMPLE)
        self.put("notes.txt", b"hello")
        got = later.take_inbox(str(self.box), "Launcher phone")
        self.assertEqual([r["name"] for r in got], ["a.parseh-later.json", "b.parseh-later.json"], "oldest first")
        self.assertEqual((got[0]["ok"], got[1]["ok"], got[1]["added"], got[1]["source"]["name"]),
                         (False, True, 5, "Example Reader"))
        self.assertIn("made for a newer Parseh", got[0]["error"])
        self.assertEqual(sorted(os.listdir(self.box)), ["c.parseh-later.json.part", "notes.txt", "refused"])
        self.assertEqual(sorted(os.listdir(self.box / "refused")), ["a.parseh-later.json", "a.parseh-later.json.why.txt"])
        self.assertIn("made for a newer Parseh", (self.box / "refused" / "a.parseh-later.json.why.txt").read_text())
        self.assertEqual(later.all_of()[0]["by"], "Launcher phone")
        said = later.inbox_refused(str(self.box))
        self.assertEqual([r["name"] for r in said], ["a.parseh-later.json"])
        self.assertIn("version 2", said[0]["why"])
        self.assertEqual(later.take_inbox(str(self.box)), [], "nothing whole is left")
        # dismissed: the file and its words go
        self.assertTrue(later.inbox_dismiss(str(self.box), "a.parseh-later.json"))
        self.assertEqual(os.listdir(self.box / "refused"), [])
        self.assertFalse(later.inbox_dismiss(str(self.box), "a.parseh-later.json"))
        for bad in ("../x", "refused/x", "", ".hidden", "a.why.txt", None):
            with self.assertRaises(ValueError):
                later.inbox_dismiss(str(self.box), bad)

    def test_receipt_is_scoped_to_its_inbox_and_expires(self):
        folder = str(self.box)
        self.put("one.parseh-later.json", SAMPLE)
        other = self.tmp / "another-inbox"
        other.mkdir()
        with patch.object(later, "_RECEIPTS", later.OrderedDict()), patch.object(later.time, "monotonic") as clock:
            clock.return_value = 100
            [added] = later.take_inbox(folder)
            self.assertEqual(later.take_inbox(str(other), receipts=True), [])
            self.assertEqual(later.take_inbox(folder, receipts=True), [added])
            self.put("one.parseh-later.json", SAMPLE)
            [duplicate] = later.take_inbox(folder, receipts=True)
            self.assertEqual((duplicate["added"], duplicate["ignored"]), (0, added["added"]))
            clock.return_value += later.RECEIPT_SECONDS + 1
            self.assertEqual(later.take_inbox(folder, receipts=True), [])

    def test_a_big_file_is_refused_without_being_read(self):
        self.put("big.parseh-later.json", too_big())
        [r] = later.take_inbox(str(self.box))
        self.assertIn("at most 2 MB", r["error"])
        self.assertTrue((self.box / "refused" / "big.parseh-later.json").is_file())

    def test_the_cap_of_200_and_the_30_days(self):
        for i in range(205):
            self.put("f%03d.parseh-later.json" % i, doc([{"lang": "it", "text": "parola %d" % i}]), age=1000 - i)
        (self.box / "refused").mkdir()
        old = self.put("refused/old.parseh-later.json", b"{}", age=31 * 86400)
        self.put("refused/old.parseh-later.json.why.txt", b"x", age=31 * 86400)
        young = self.put("refused/young.parseh-later.json", b"{}", age=29 * 86400)
        got = later.take_inbox(str(self.box))
        self.assertEqual(len(got), 200)
        self.assertEqual(got[0]["name"], "f000.parseh-later.json")
        self.assertEqual(len(later.all_of()), 200)
        self.assertFalse(old.exists())
        self.assertTrue(young.exists())
        self.assertEqual(len(later.take_inbox(str(self.box))), 5)

    def test_a_disk_that_will_not_write_leaves_the_file_where_it_is(self):
        self.put("a.parseh-later.json", SAMPLE)
        with patch.object(later, "apply_ops", side_effect=OSError("no space left")):
            [r] = later.take_inbox(str(self.box))
        self.assertFalse(r["ok"])
        self.assertIn("no space left", r["error"])
        self.assertTrue((self.box / "a.parseh-later.json").is_file())

    def test_no_folder_no_inbox(self):
        self.assertEqual(later.take_inbox(""), [])
        self.assertEqual(later.take_inbox(str(self.tmp / "none")), [])
        self.assertEqual(later.inbox_refused(""), [])

    def test_the_variable(self):
        try:
            self.assertEqual(appmode.reload({"PARSEH_APP_INBOX": str(self.box)}), False)
            self.assertEqual(appmode.inbox(), "", "never an inbox outside the app mode")
            appmode.reload({"PARSEH_APP": "android", "PARSEH_APP_KEY": "k" * 40, "PARSEH_APP_INBOX": " %s/ " % self.box})
            self.assertEqual(appmode.inbox(), str(self.box))
            appmode.reload({"PARSEH_APP": "android", "PARSEH_APP_KEY": "k" * 40, "PARSEH_APP_INBOX": "inbox"})
            self.assertEqual(appmode.inbox(), "", "a relative path is no inbox")
            appmode.reload({"PARSEH_APP": "android", "PARSEH_APP_KEY": "k" * 40})
            self.assertEqual(appmode.inbox(), "")
        finally:
            appmode.reload({})


# ------------------------------------------------------------------ the doors
class Served(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import serve
        import network
        import offline
        cls.serve, cls.network = serve, network
        cls._td = tempfile.TemporaryDirectory()
        tmp = Path(cls._td.name)
        cls.tmp = tmp
        cls.box = tmp / "inbox"
        cls.patches = [
            patch.object(serve.Handler, "log_request", lambda *a, **k: None),
            patch.object(network, "STORE", str(tmp / "config" / "network.json")),
            patch.object(prefs, "STORE", str(tmp / "config" / "prefs.json")),
            patch.object(offline, "DIGESTS", str(tmp / "config" / "digests.json")),
            patch.object(offline, "WHERES", str(tmp / "config" / "wheres.json")),
        ]
        for p in cls.patches:
            p.start()
        network._CACHE.update({"key": None, "doc": None})
        cls.srv = serve.Server(("127.0.0.1", 0), serve.Handler, None)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        for p in reversed(cls.patches):
            p.stop()
        cls.network._CACHE.update({"key": None, "doc": None})
        cls._td.cleanup()

    def setUp(self):
        if os.path.exists(prefs.STORE):
            os.unlink(prefs.STORE)

    def ask(self, method, path, data=None, ctype=later.MIME, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        h = {"Content-Type": ctype} if ctype else {}
        h.update(headers or {})
        c.request(method, path, body=data, headers=h)
        r = c.getresponse()
        text = r.read().decode("utf-8", "replace")
        c.close()
        try:
            return r.status, json.loads(text)
        except ValueError:
            return r.status, text

    def test_the_door_takes_a_file_and_answers_what_it_did(self):
        status, got = self.ask("POST", "/__later/receive?by=Linux%20computer%20%C2%B7%20Chrome", SAMPLE)
        self.assertEqual(status, 200, got)
        self.assertEqual((got["ok"], got["added"], got["ignored"], got["live"], len(got["ids"])), (True, 5, 0, 5, 5))
        self.assertEqual(got["source"], {"id": "org.example.reader", "name": "Example Reader"})
        status, all_ = self.ask("GET", "/__later?all=1", ctype=None)
        self.assertEqual({f["kind"] for f in all_["items"]}, {"outside"})
        self.assertEqual(all_["items"][0]["by"], "Linux computer · Chrome")
        status, one = self.ask("GET", "/__later?ref=%40org.example.reader", ctype=None)
        self.assertEqual((status, len(one["items"])), (200, 5))
        status, c = self.ask("GET", "/__later?counts=1", ctype=None)
        self.assertEqual(c["counts"][0]["title"], "Example Reader")
        # application/json does as well; a charset is fine
        status, got = self.ask("POST", "/__later/receive", SAMPLE, "application/json; charset=utf-8")
        self.assertEqual((status, got["ignored"]), (200, 5))

    def test_the_door_refuses_in_words_and_changes_nothing(self):
        status, got = self.ask("POST", "/__later/receive", (FIX / "refused-entry-3-no-text.parseh-later.json").read_bytes())
        self.assertEqual((status, got["ok"]), (400, False))
        self.assertEqual(got["error"], "entry 3: an entry has the text to review")
        status, got = self.ask("POST", "/__later/receive", SAMPLE, "text/plain")
        self.assertEqual(status, 415)
        self.assertIn(later.MIME, got["error"])
        status, got = self.ask("POST", "/__later/receive", SAMPLE, None)
        self.assertEqual(status, 415)
        status, _ = self.ask("GET", "/__later/receive", ctype=None)
        self.assertEqual(status, 405)
        self.assertEqual(later.all_of(tombstones=True), [])

    def test_a_file_over_2_mb_is_refused_before_it_is_read(self):
        s = socket.create_connection(("127.0.0.1", self.port), timeout=30)
        s.sendall(("POST /__later/receive HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nContent-Type: %s\r\n"
                   "Content-Length: %d\r\n\r\n" % (self.port, later.MIME, later.MAX_FILE + 1)).encode())
        got = b""
        while b"\r\n\r\n" not in got or not got.rstrip().endswith(b"}"):
            chunk = s.recv(65536)
            if not chunk:
                break
            got += chunk
        s.close()
        self.assertTrue(got.startswith(b"HTTP/1.0 413") or got.startswith(b"HTTP/1.1 413"), got[:80])
        self.assertIn(b"at most 2 MB", got)
        # and one exactly at the limit is read (and refused for what it says, not its size)
        head = doc([{"lang": "it", "text": "parola"}])
        data = head[:-1] + b" " * (later.MAX_FILE - len(head)) + head[-1:]
        self.assertEqual(len(data), later.MAX_FILE)
        status, got = self.ask("POST", "/__later/receive", data)
        self.assertEqual(status, 200, got)

    def test_another_site_cannot_send_one(self):
        for h in ({"Sec-Fetch-Site": "cross-site", "Origin": "https://evil.example"},
                  {"Sec-Fetch-Site": "same-site", "Origin": "http://127.0.0.1:1"},
                  {"Origin": "https://evil.example"}):
            status, got = self.ask("POST", "/__later/receive", SAMPLE, headers=h)
            self.assertEqual(status, 403, h)
            self.assertIn("only Parseh's own pages may change anything", got["error"])
        status, _ = self.ask("POST", "/__later/receive", SAMPLE, headers={"Sec-Fetch-Site": "same-origin"})
        self.assertEqual(status, 200)

    def test_a_device_not_let_in_is_refused(self):
        with patch.object(self.network, "needs_code", lambda *a, **k: True), \
                patch.object(self.network, "let_in", lambda *a, **k: False):
            status, got = self.ask("POST", "/__later/receive", SAMPLE)
        self.assertEqual(status, 403)
        self.assertEqual(later.all_of(), [])

    def test_no_inbox_no_inbox_doors(self):
        self.assertEqual(appmode.inbox(), "")
        for method, path in (("POST", "/__later/inbox"), ("GET", "/__later/inbox"), ("POST", "/__later/inbox/dismiss")):
            status, _ = self.ask(method, path, b"{}" if method == "POST" else None, "application/json")
            self.assertEqual(status, 404, path)

    def test_the_inbox_doors_and_the_pages_that_take_it(self):
        self.box.mkdir(exist_ok=True)
        with patch.object(appmode, "inbox", lambda: str(self.box)), patch.object(appmode, "name", lambda: "Launcher phone"):
            (self.box / "one.parseh-later.json").write_bytes(SAMPLE)
            (self.box / "bad.parseh-later.json").write_bytes(b"{}")
            (self.box / "two.parseh-later.json.part").write_bytes(SAMPLE)
            status, got = self.ask("POST", "/__later/inbox", b"", "application/json")
            self.assertEqual(status, 200, got)
            rows = {r["name"]: r for r in got["files"]}
            self.assertEqual(set(rows), {"one.parseh-later.json", "bad.parseh-later.json"})
            self.assertEqual((rows["one.parseh-later.json"]["ok"], rows["one.parseh-later.json"]["added"],
                              rows["one.parseh-later.json"]["source"]["name"]), (True, 5, "Example Reader"))
            self.assertEqual((rows["bad.parseh-later.json"]["ok"], rows["bad.parseh-later.json"]["error"]),
                             (False, "not a Review later file"))
            self.assertEqual(later.all_of()[0]["by"], "Launcher phone")
            status, got = self.ask("GET", "/__later/inbox", ctype=None)
            self.assertEqual([r["name"] for r in got["refused"]], ["bad.parseh-later.json"])
            status, got = self.ask("POST", "/__later/inbox/dismiss", json.dumps({"name": "../x"}).encode(), "application/json")
            self.assertEqual(status, 400)
            status, got = self.ask("POST", "/__later/inbox/dismiss", json.dumps({"name": "bad.parseh-later.json"}).encode(),
                                   "application/json")
            self.assertEqual((status, got["dismissed"]), (200, True))
            self.assertEqual(self.ask("GET", "/__later/inbox", ctype=None)[1]["refused"], [])
            # the .part is renamed: the Review later page takes it when it is served, and so does the hub
            os.replace(self.box / "two.parseh-later.json.part", self.box / "two.parseh-later.json")
            (self.box / "two.parseh-later.json").write_bytes(doc([{"lang": "it", "text": "ciao"}]))
            status, _ = self.ask("GET", "/later/", ctype=None)
            self.assertEqual(status, 200)
            self.assertFalse((self.box / "two.parseh-later.json").exists())
            self.assertIn("ciao", [f["text"] for f in later.all_of()])
            (self.box / "three.parseh-later.json").write_bytes(doc([{"lang": "it", "text": "grazie"}]))
            status, html = self.ask("GET", "/", ctype=None)
            self.assertEqual(status, 200)
            self.assertFalse((self.box / "three.parseh-later.json").exists())
            self.assertIn('data-hub-count="nlater"', html)
            status, got = self.ask("GET", "/__hub/counts", ctype=None)
            self.assertEqual(status, 200)
            self.assertIn("7 chunks", got["nlater"], "the hub's door counts what was just taken")


# ------------------------------------------------------------------ sync
def _older_later():
    spec = importlib.util.spec_from_file_location("later_a070", str(FIX / "later_a070.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Sync(unittest.TestCase):
    def setUp(self):
        from syncfake import World
        import syncexchange
        import synclog
        self.X, self.synclog = syncexchange, synclog
        self.w = World("A", "B", "C").__enter__()
        self.A, self.B, self.C = self.w.A, self.w.B, self.w.C

    def tearDown(self):
        self.w.__exit__(None, None, None)

    def items(self, inst):
        with self.w.on(inst):
            return (prefs._read().get("later") or {}).get("items") or {}

    def sync(self, a, b):
        with self.w.on(a):
            got = self.X.sync_with(b.id)
        self.assertTrue(got["complete"], got)
        self.assertEqual(got["failed"], {}, got)
        return got

    def test_both_ways_between_two_a071_installs(self):
        with self.w.on(self.A):
            ids_a = later.receive(SAMPLE, "A")["ids"]
            book = {"id": "later:book:/books/english/mini-en/reader/:1.1-1:0:h", "kind": "book",
                    "ref": "/books/english/mini-en/reader/", "text": "wound the clock", "en": "turned",
                    "sentence": "He wound the clock.", "sentenceEn": "Il caricò l'orologio.", "at": time.time()}
            later.apply_ops([{"op": "add", "record": book}], "A")
        with self.w.on(self.B):
            ids_b = later.receive((FIX / "other-sender.parseh-later.json").read_bytes(), "B")["ids"]
        got = self.sync(self.A, self.B)
        self.assertEqual(got["taken"], ["later:" + i for i in ids_b], "A took B's; B took A's when nudged")
        self.assertTrue(got["nudged"].get("complete"), got)
        a, b = self.items(self.A), self.items(self.B)
        self.assertEqual(a, b)
        self.assertEqual(len(a), 7)
        with self.w.on(self.B):
            seen = {f["id"]: f for f in later.all_of()}
        self.assertEqual(seen[ids_a[0]]["where"]["link"], "exreader://item/118")
        self.assertEqual(seen[book["id"]]["sentenceEn"], "Il caricò l'orologio.")
        self.assertEqual(seen[ids_b[0]]["title"], "Example Notes")

    def test_passed_on_by_an_install_that_only_received_it(self):
        # A -> B -> C: what B only received from A is handed on whole, never as a deletion
        with self.w.on(self.A):
            ids = later.receive(SAMPLE, "A")["ids"]
        self.sync(self.A, self.B)
        got = self.sync(self.B, self.C)
        self.assertEqual(self.items(self.C), self.items(self.A))
        with self.w.on(self.B):
            for i in ids:
                d = self.X.describe("later:" + i)
                self.assertEqual((d["ok"], d["deleted"]), (True, False), d)
            self.synclog.scan()
            self.assertFalse(any(r["deleted"] for r in self.synclog.rows("later:")))
        self.assertEqual(len(got["failed"]), 0)

    def test_through_an_older_install_that_refuses_the_kind(self):
        old = _older_later()
        self.assertEqual(old.KINDS, ("book", "video"))
        with self.w.on(self.A):
            ids = later.receive(SAMPLE, "A")["ids"]
            rec = later.all_of()[0]
        with self.assertRaises(ValueError):
            old.clean_record(rec)                                  # it does refuse the kind
        # B runs a0.7.0's lib/later.py: the sync writes the flags without asking it, and does not fail
        with patch.dict(sys.modules, {"later": old}):
            self.sync(self.A, self.B)
        a, b = self.items(self.A), self.items(self.B)
        self.assertEqual(a, b, "kept there word for word")
        with self.w.on(self.B), patch.dict(sys.modules, {"later": old}):
            self.assertEqual(old.all_of(), [], "never shown there")
            self.assertEqual(old.counts()["total"], 0)
            # the older Parseh writes the file for a flag of its own: what it cannot read stays
            book = {"id": "later:book:/books/english/mini-en/reader/:1.1-1:0:h", "kind": "book",
                    "ref": "/books/english/mini-en/reader/", "text": "wound", "at": time.time()}
            self.assertEqual(old.apply_ops([{"op": "add", "record": book}], "B")["live"], 1)
        b = self.items(self.B)
        self.assertEqual({k: v for k, v in b.items() if k != book["id"]}, a)
        # and hands them on whole to an a0.7.1 install beyond it
        with patch.dict(sys.modules, {"later": old}):
            self.sync(self.B, self.C)
        with self.w.on(self.C):
            seen = {f["id"]: f for f in later.all_of()}
        self.assertEqual(set(ids) | {book["id"]}, set(seen))
        self.assertEqual({i: seen[i] for i in ids}, {i: a[i] for i in ids})


# ------------------------------------------------------------------ the page's source
class Source(unittest.TestCase):
    JS = (ROOT / "lib" / "later.js").read_text(encoding="utf-8")

    def test_the_kind_and_the_shapes_are_the_computers(self):
        self.assertIn("(outside):(@' + RDNS + ')", self.JS)
        self.assertIn("var RDNS = '[a-z][a-z0-9_]*(?:\\\\.[a-z][a-z0-9_]*)+';", self.JS)
        self.assertIn('_RDNS = r"[a-z][a-z0-9_]*(?:\\.[a-z][a-z0-9_]*)+"', (ROOT / "lib" / "later.py").read_text())
        self.assertIn("'application/vnd.parseh.later+json'", self.JS)
        self.assertEqual(later.MIME, "application/vnd.parseh.later+json")

    def test_the_link_rule_never_lets_a_script_through(self):
        self.assertIn("var NEVER_SCHEME = /^(javascript|data|file|content|blob|intent|about|vbscript)$/;", self.JS)
        self.assertNotIn("innerHTML", self.JS)


if __name__ == "__main__":
    unittest.main()
