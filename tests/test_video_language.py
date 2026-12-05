# SPDX-License-Identifier: GPL-3.0-or-later
"""A video's language (a0.7.3, P2; the owner's point 9: a Persian video filed under English).

    flock ~/.cache/parseh-suite.lock python3 -m unittest tests/test_video_language.py

  * lib/scriptguess.py: a transcript mostly in another script than the chosen language's is named, whatever the
    chosen language's `chars` (English has none); the same script, a mixed text or too little text says nothing;
    which language of a shared script it looks like (Persian / Arabic, Japanese / Chinese, the Latin ones);
  * ytpages.language_doubt: the 409 answer, and `lang_sure` as the person's "it is the one chosen";
  * youtube/lib/vidlang.py: the plan says what will happen and refuses in words (the same language, the place
    taken, an editor open); the change moves the folder, rewrites video.json, takes away the old language's word
    lines and variety, keeps the rest, and the flags to review later say the new language;
  * and SYNC, with two installs in one process (tests/syncfake.py) and the real rules: the change travels as a
    MOVE -- the partner renames its own folder, takes only the files that differ (the film is never sent), asks
    nothing, and shows the video under its new language; both ways between two computers, and between a computer
    and a device that only calls (its own send); a partner that edited its copy meanwhile is asked about the old
    one, and the new one comes without its film crossing the wire.
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
for p in (os.path.join(ROOT, "lib"), os.path.join(ROOT, "youtube", "lib")):
    if p not in sys.path:
        sys.path.insert(0, p)
from syncfake import World      # noqa: E402
import later                    # noqa: E402
import scriptguess              # noqa: E402
import syncexchange as X        # noqa: E402
import syncid                   # noqa: E402
import synclock                 # noqa: E402
import synclog                  # noqa: E402
import syncrules as R           # noqa: E402
import vidlang                  # noqa: E402
import ytpages                  # noqa: E402

FA = ("0:00\nسلام، امروز می‌خواهیم درباره‌ی زندگی در تهران صحبت کنیم\n"
      "0:05\nاین یک ویدیوی کوتاه است و ما با هم گپ می‌زنیم\n")
EN = ("0:00\nHello and welcome, today we are going to talk about the life in the city\n"
      "0:05\nThis is a short video and we will have a chat together\n")
FILM = os.urandom(1 << 18)                 # a quarter of a megabyte that must never cross twice


def video(inst, vid="vidAAAAAAA1", lang="en", folder="english", film=FILM, words=True):
    base = "youtube/videos/%s/%s/" % (folder, vid)
    inst.w(base + "video.json", json.dumps({"id": vid, "title": "Tehran", "channel": "Ch", "language": lang,
                                            "gloss": "en", "variety": "x", "added": "2026-11-30"}, indent=2))
    segs = [{"start": 0.0, "text": "سلام، امروز می‌خواهیم",
             "chunks": [dict({"fa": "سلام", "en": "hello"}, **({"words": "سلام"} if words else {})),
                        {"fa": "امروز می‌خواهیم", "en": "today we want"}]},
            {"start": 5.0, "text": "این یک ویدیوی کوتاه است",
             "chunks": [{"fa": "این یک ویدیوی کوتاه است", "en": "this is a short video"}]}]
    inst.w(base + "annotations.json", json.dumps({"segments": segs}, ensure_ascii=False, indent=2))
    inst.w(base + "transcript.txt", FA)
    inst.w(base + "media.mp4", film)
    inst.w(base + "markdown/en/n1/source.md", "a note\n")
    inst.w(base + "markdown/en/n1/meta.json", '{"title": "n"}')
    return "video:%s/%s" % (folder, vid), inst.p(base.rstrip("/"))


class ScriptGuess(unittest.TestCase):
    def test_another_script_is_named_whatever_the_chosen_languages_chars(self):
        got = scriptguess.check(FA, "en")
        self.assertEqual((got["chosen"], got["looks"]), ("en", "fa"))
        self.assertEqual(got["question"], "This text looks like Persian, not English — which is it?")
        self.assertEqual(scriptguess.check(EN, "fa")["looks"], "en")
        self.assertEqual(scriptguess.check("今日はいい天気ですね。散歩に行きましょう。カフェでコーヒーを飲みます。", "en")["looks"], "ja")
        self.assertEqual(scriptguess.check("今天天气很好。我们去散步吧。然后在咖啡馆喝咖啡。我很高兴见到你。", "en")["looks"], "zh")
        self.assertEqual(scriptguess.check("مرحبا بكم في هذه الحلقة الجديدة من البرنامج اليومية مع المذيعة", "en")["looks"], "ar")
        self.assertEqual(scriptguess.check("नमस्ते, आज हम शहर के जीवन के बारे में बात करेंगे और देखेंगे", "en")["looks"], "hi")
        fr = "Bonjour et bienvenue, aujourd'hui je vais vous parler de la vie dans les villes et ce qui est"
        self.assertEqual(scriptguess.check(fr, "fa")["looks"], "fr")

    def test_silent_when_it_fits_is_mixed_or_too_short(self):
        self.assertIsNone(scriptguess.check(FA, "fa"))
        self.assertIsNone(scriptguess.check(FA, "ar"), "the same script: not this check's question")
        self.assertIsNone(scriptguess.check(EN, "en"))
        self.assertIsNone(scriptguess.check(EN, "fr"), "Latin under another Latin language: not asked")
        self.assertIsNone(scriptguess.check("0:00\nسلام\n0:01\n[Music]\n", "en"), "too few letters")
        mixed = "Hello and welcome to the show " + "سلام و خوش آمدید به برنامه"
        self.assertIsNone(scriptguess.check(mixed, "en"))
        self.assertIsNone(scriptguess.check(FA, "xx"))

    def test_the_door_answer_and_sure(self):
        import languages
        en = languages.get("en")
        got = ytpages.language_doubt({"lang": "en"}, FA, en)
        self.assertFalse(got["ok"])
        self.assertEqual(got["language_check"]["looks"], "fa")
        self.assertIsNone(ytpages.language_doubt({"lang": "en", "lang_sure": True}, FA, en))
        self.assertIsNone(ytpages.language_doubt({"lang": "fa"}, FA, languages.get("fa")))


class Base(unittest.TestCase):
    names = ("A", "B")

    def setUp(self):
        self.w = World(*self.names).__enter__()
        for inst in self.w.installs:
            with self.w.on(inst):
                syncid.set_name(inst.name)
        self._rules = dict(X.RULES)
        self._hooks = (list(X.ON_TAKEN), list(X.BEFORE_PULL), list(X.AFTER_PULL), list(X.AFTER_PUSH))
        R.install()

    def tearDown(self):
        X.RULES.clear()
        X.RULES.update(self._rules)
        X.ON_TAKEN[:], X.BEFORE_PULL[:], X.AFTER_PULL[:], X.AFTER_PUSH[:] = self._hooks
        R.close()
        self.w.__exit__(None, None, None)

    def on(self, inst, fn, *a, **kw):
        with self.w.on(inst):
            return fn(*a, **kw)

    def units(self, inst, prefix=""):
        with self.w.on(inst):
            synclog.scan()
            return {r["unit"]: r["hash"] for r in synclog.rows(prefix, deleted=False)}

    def meta(self, inst, rel):
        return json.loads(inst.read(rel + "/video.json"))

    def shelf(self, inst):
        """What the videos' shelf of `inst` shows: {(language, channel): [ids]} (ytpages.list_channels)."""
        was = ytpages.VIDEOS
        ytpages.VIDEOS = inst.p("youtube/videos")
        try:
            return {(c["lang"], c["name"]): sorted(m["id"] for m in c["videos"]) for c in ytpages.list_channels()}
        finally:
            ytpages.VIDEOS = was


class Change(Base):
    names = ("A",)

    def test_plan_says_what_happens_and_refuses_in_words(self):
        A = self.w.A
        uid, vdir = video(A)
        with self.w.on(A):
            p = vidlang.plan(vdir)
            self.assertEqual(p["from"]["code"], "en")
            self.assertIn({"code": "fa", "name": "Persian"}, p["languages"])
            p = vidlang.plan(vdir, "fa")
            self.assertNotIn("refused", p)
            self.assertIn("It moves from the English videos to the Persian videos.", p["lines"])
            self.assertTrue(any("word divisions of 1 chunk" in t for t in p["lines"]), p["lines"])
            self.assertNotIn("warn", p, "Persian text under Persian: nothing to warn of")
            self.assertIn("Persian", vidlang.plan(vdir, "de")["warn"])
            self.assertEqual(vidlang.plan(vdir, "en")["refused"], "It is in English already.")
            self.assertIn("not a language", vidlang.plan(vdir, "zz")["refused"])
            tok = synclock.open_editor(uid, "the transcript editor")
            try:
                self.assertIn("open in the transcript editor", vidlang.plan(vdir, "fa")["refused"])
                with self.assertRaises(vidlang.Refused):
                    vidlang.change(vdir, "fa")
            finally:
                synclock.close_editor(tok)
        video(A, folder="persian", lang="fa")       # the same id under Persian already: the place is taken
        with self.w.on(A):
            self.assertIn("already filed under Persian", vidlang.plan(vdir, "fa")["refused"])

    def test_change_moves_rewrites_and_keeps(self):
        A = self.w.A
        uid, vdir = video(A)
        with self.w.on(A):
            synclog.scan()
            later.apply_ops([{"op": "add", "record": {"id": "later:video:vidAAAAAAA1:0:0:x1", "kind": "video",
                                                      "ref": "vidAAAAAAA1", "lang": "en", "text": "سلام",
                                                      "where": {"start": 0, "j": 0, "text": "سلام"}}}])
            got = vidlang.change(vdir, "fa")
            self.assertEqual((got["from"], got["to"], got["dir"], got["cleared"]), ("en", "fa", "persian/vidAAAAAAA1", 1))
            self.assertEqual([e["lang"] for e in later.all_of("vidAAAAAAA1")], ["fa"])
        self.assertFalse(os.path.exists(vdir))
        rel = "youtube/videos/persian/vidAAAAAAA1"
        m = self.meta(A, rel)
        self.assertEqual(m["language"], "fa")
        self.assertNotIn("variety", m, "a variety of English is not one of Persian")
        self.assertEqual((m["title"], m["channel"]), ("Tehran", "Ch"))
        ann = json.loads(A.read(rel + "/annotations.json"))
        chunks = [c for s in ann["segments"] for c in s["chunks"]]
        self.assertFalse(any("words" in c for c in chunks), "the old language's word lines go")
        self.assertEqual([c["en"] for c in chunks], ["hello", "today we want", "this is a short video"])
        self.assertEqual(A.read(rel + "/media.mp4"), FILM)
        self.assertEqual(A.read(rel + "/transcript.txt").decode("utf-8"), FA)
        self.assertEqual(A.read(rel + "/markdown/en/n1/source.md"), b"a note\n")
        self.assertEqual(self.shelf(A), {("fa", "Ch"): ["vidAAAAAAA1"]})
        with self.w.on(A):
            old = synclog.get(uid)
            self.assertTrue(old["deleted"])
            self.assertEqual(old["moved_to"], "video:persian/vidAAAAAAA1")
            new = synclog.get("video:persian/vidAAAAAAA1")
            self.assertFalse(new["deleted"])
            self.assertEqual(new["vv"], old["vv"], "the next version of the same thing")
            self.assertEqual(synclog.get("note:video/english/vidAAAAAAA1/en/n1")["moved_to"],
                             "note:video/persian/vidAAAAAAA1/en/n1")
            self.assertTrue(synclog.made_here("video:persian/vidAAAAAAA1"))
            # a scan afterwards records nothing more: the move was recorded whole
            self.assertEqual([c["unit"] for c in synclog.scan() if not c["unit"].startswith("later:")], [],
                             "(the flag's new language is a change of its own)")


class TwoComputers(Base):
    def pull(self, into, frm):
        got = self.on(into, X.sync_from, frm.id)
        self.assertTrue(got["complete"], got)
        return got

    def test_a_move_travels_as_a_move(self):
        A, B = self.w.A, self.w.B
        uid, vdir = video(A)
        self.pull(B, A)
        self.assertEqual(self.shelf(B), {("en", "Ch"): ["vidAAAAAAA1"]})
        self.on(A, vidlang.change, vdir, "fa")
        got = self.pull(B, A)
        new = "video:persian/vidAAAAAAA1"
        self.assertEqual(got["moved"], [[uid, new]])
        self.assertIn(new, got["taken"])
        self.assertLess(got["blobs"]["bytes"], len(FILM) // 4, "the film is never sent a second time")
        self.assertEqual(got["blobs"]["local"], 0, "nor copied: it was renamed with its folder")
        self.assertEqual(got["held"], [], "no question asked")
        rel = "youtube/videos/persian/vidAAAAAAA1"
        self.assertFalse(os.path.exists(B.p("youtube/videos/english/vidAAAAAAA1")))
        self.assertEqual(self.meta(B, rel)["language"], "fa")
        self.assertEqual(B.read(rel + "/media.mp4"), FILM)
        self.assertEqual(B.read(rel + "/markdown/en/n1/source.md"), b"a note\n")
        self.assertEqual(self.shelf(B), {("fa", "Ch"): ["vidAAAAAAA1"]}, "under its new heading")
        self.assertEqual(self.units(A), self.units(B))
        self.assertFalse(hasattr(R, "questions"))           # the module asks none (a0.8.0)...
        for inst in (A, B):                                 # ...and neither install holds one
            self.assertEqual(self.on(inst, X.pending), [], inst.name)
        # and nothing more either way
        again = self.pull(A, B)
        self.assertEqual((again["taken"], again["moved"], again["blobs"]["bytes"]), ([], [], 0))
        again = self.pull(B, A)
        self.assertEqual((again["taken"], again["moved"], again["blobs"]["bytes"]), ([], [], 0))
        # moved back on B: the same way home
        self.on(B, vidlang.change, B.p(rel), "en")
        got = self.pull(A, B)
        self.assertEqual(got["moved"], [[new, uid]])
        self.assertEqual(self.shelf(A), {("en", "Ch"): ["vidAAAAAAA1"]})
        self.assertLess(got["blobs"]["bytes"], len(FILM) // 4)
        self.assertEqual(self.units(A), self.units(B))

    def test_a_copy_edited_meanwhile_comes_back_and_nothing_crosses_twice(self):
        A, B = self.w.A, self.w.B
        uid, vdir = video(A)
        self.pull(B, A)
        B.w("youtube/videos/english/vidAAAAAAA1/transcript.txt", FA + "0:09\nیک خط دیگر\n")
        self.on(A, vidlang.change, vdir, "fa")
        got = self.pull(B, A)
        self.assertEqual(got["moved"], [], "changed here too: not moved silently")
        self.assertIn("video:persian/vidAAAAAAA1", got["taken"])
        self.assertEqual(got["held"], [], "never asked (a0.8.0)")
        self.assertLess(got["blobs"]["bytes"], len(FILM) // 4, "the film is found on this shelf, not sent")
        self.assertTrue(os.path.isdir(B.p("youtube/videos/english/vidAAAAAAA1")), "nothing lost without a word")
        # the edit met the move's deletion: the edited copy, with its note, wins and goes back to A
        line = [e for e in self.on(B, R.settled) if e["unit"] == uid]
        self.assertEqual([(e["what"], e["deleted_here"]) for e in line], [("back", False)])
        self.pull(A, B)
        self.assertIn("یک خط دیگر".encode(), A.read("youtube/videos/english/vidAAAAAAA1/transcript.txt"))
        self.assertEqual(A.read("youtube/videos/english/vidAAAAAAA1/markdown/en/n1/source.md"), b"a note\n")
        self.assertEqual(self.units(A), self.units(B))


class ThreeInstalls(Base):
    names = ("A", "B", "C")

    def test_the_move_is_told_on(self):
        A, B, C = self.w.A, self.w.B, self.w.C
        uid, vdir = video(A)
        self.on(B, X.sync_from, A.id)
        self.on(C, X.sync_from, B.id)
        self.on(A, vidlang.change, vdir, "fa")
        self.on(B, X.sync_from, A.id)
        got = self.on(C, X.sync_from, B.id)
        self.assertEqual(got["moved"], [[uid, "video:persian/vidAAAAAAA1"]], "B tells C where it went")
        self.assertEqual(got["held"], [])
        self.assertEqual(self.shelf(C), {("fa", "Ch"): ["vidAAAAAAA1"]})
        self.assertLess(got["blobs"]["bytes"], len(FILM) // 4)


class ADevice(Base):
    names = ("C", "D")

    def setUp(self):
        super().setUp()
        self.w.device(self.w.D, calls_only=True)

    def tearDown(self):
        calls = list(self.w.to_calls_only)
        super().tearDown()
        self.assertEqual(calls, [], "something called the partner that only calls")

    def dsync(self):
        got = self.on(self.w.D, X.sync_with, self.w.C.id)
        self.assertTrue(got.get("complete"), got)
        return got

    def test_changed_on_the_device_and_on_the_computer(self):
        C, D = self.w.C, self.w.D
        uid, vdir = video(C)
        self.dsync()
        self.assertEqual(self.shelf(D), {("en", "Ch"): ["vidAAAAAAA1"]})
        # on the device: its own send carries the move, and C renames its folder
        self.on(D, vidlang.change, D.p("youtube/videos/english/vidAAAAAAA1"), "fa")
        got = self.dsync()
        self.assertLess(got["sent"]["blobs"]["bytes"], len(FILM) // 4, "the film is not sent again")
        self.assertEqual(got["sent"]["theirs"]["moved"], [[uid, "video:persian/vidAAAAAAA1"]])
        self.assertEqual(self.shelf(C), {("fa", "Ch"): ["vidAAAAAAA1"]})
        self.assertEqual(C.read("youtube/videos/persian/vidAAAAAAA1/media.mp4"), FILM)
        for inst in (C, D):                                 # neither install holds a question
            self.assertEqual(self.on(inst, X.pending), [], inst.name)
        self.assertEqual(self.units(C), self.units(D))
        # on the computer: the device's pull renames its own
        self.on(C, vidlang.change, C.p("youtube/videos/persian/vidAAAAAAA1"), "ar")
        got = self.dsync()
        self.assertEqual(got["moved"], [["video:persian/vidAAAAAAA1", "video:arabic/vidAAAAAAA1"]])
        self.assertLess(got["blobs"]["bytes"], len(FILM) // 4)
        self.assertEqual(self.shelf(D), {("ar", "Ch"): ["vidAAAAAAA1"]})
        for inst in (C, D):                                 # neither install holds a question
            self.assertEqual(self.on(inst, X.pending), [], inst.name)
        self.assertEqual(self.units(C), self.units(D))


class LastLanguage(unittest.TestCase):
    def test_the_video_added_last(self):
        import tempfile
        import shutil
        d = tempfile.mkdtemp(prefix="parseh-vidlang-")
        was = ytpages.VIDEOS
        try:
            ytpages.VIDEOS = d
            self.assertEqual(vidlang.last_language(), "")
            for folder, vid, lang, day in (("persian", "a" * 11, "fa", "2026-11-01"),
                                           ("italian", "b" * 11, "it", "2026-11-20"),
                                           ("english", "c" * 11, "en", "2026-11-10")):
                os.makedirs(os.path.join(d, folder, vid))
                with open(os.path.join(d, folder, vid, "video.json"), "w") as fh:
                    json.dump({"id": vid, "language": lang, "added": day}, fh)
            self.assertEqual(vidlang.last_language(), "it")
        finally:
            ytpages.VIDEOS = was
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
