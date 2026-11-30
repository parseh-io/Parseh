# SPDX-License-Identifier: GPL-3.0-or-later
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
sys.path[:0] = [str(ROOT / f) for f in ("youtube/lib", "lib", "tests")]
import ytcaptions as yt
import ytpages
import ytcaptions_fixture as fixture
import wordtimes

REAL_READ = yt._read      # the tests below that drive real sockets; the others replay the fixture

class Subtitles(unittest.TestCase):
    def setUp(self):
        yt._list_clear()
        self.addCleanup(yt._list_clear)
        fixture.CALLS.clear()
        self.videos = tempfile.TemporaryDirectory()
        self.addCleanup(self.videos.cleanup)
        for obj, key, value in [(yt, "_read", fixture.read), (ytpages, "VIDEOS", self.videos.name)]:
            mock = patch.object(obj, key, value)
            mock.start()
            self.addCleanup(mock.stop)

    def test_real_tracks_keep_names_and_do_not_offer_private_urls(self):
        tracks = yt.subtitles(fixture.VIDEO, "en")["tracks"]
        self.assertEqual([(t["id"], t["automatic"]) for t in tracks], [(".en", False), ("a.en", True)])
        self.assertTrue(all("url" not in t and t["name"] for t in tracks))

    def test_manual_cues_are_text_with_fractional_starts(self):
        result = yt.subtitles(fixture.VIDEO, "en", ".en")
        self.assertIsNone(result["words"])
        self.assertEqual(result["lines"], 3)
        self.assertIn("0:05.234\nBlack: Hi, my name is Naomi Black.", result["text"])
        self.assertIn("I'm a member", result["text"])

    def test_words_follow_edits_to_the_final_shelf(self):
        result = yt.subtitles(fixture.VIDEO, "en", "a.en")
        self.assertEqual(result["lines"], 2)
        doc = wordtimes.load(result["words"])
        self.assertEqual([(w["surface"], w["start"]) for w in doc["atoms"][:3]],
                         [("Hi,", 5.6), ("my", 6.0), ("name", 6.16)])
        folder = Path(self.videos.name) / fixture.VIDEO
        folder.mkdir()
        panel = result["text"].replace("Hi, my", "Hello, my")
        self.assertFalse(wordtimes.adopt(result["words"], str(folder.parent), panel, "en")["kept"])
        self.assertTrue(wordtimes.adopt(result["words"], str(folder), panel, "en")["kept"])
        adopted = json.loads((folder / "wordtimes.json").read_text())
        self.assertEqual(adopted["atoms"][1]["start"], 6.0)
        self.assertTrue(wordtimes.heard(adopted["atoms"][1]))
        self.assertFalse(wordtimes.heard(adopted["atoms"][0]))

    def test_automatic_singletons_and_only_real_offsets_marked_as_heard(self):
        raw = b'{"events":[{"tStartMs":250,"dDurationMs":100,"segs":[{"utf8":"Yes."}]}]}'
        caps, words = yt._transcript(raw, automatic=True)
        self.assertEqual(words, [{"text": "Yes.", "start": 0.25, "end": 0.35}])
        doc = wordtimes.empty("capture", "ja", [{"text": "日本", "start": 1, "end": 2}], "youtube")
        self.assertEqual([wordtimes.heard(atom) for atom in doc["atoms"]], [True, False])
        self.assertEqual(doc["atoms"][0]["start"], 1)

    def test_pasted_subtitle_file_can_carry_common_words_but_no_spurious_times(self):
        result = yt.subtitles(fixture.VIDEO, "en", "a.en")
        folder = Path(self.videos.name) / fixture.VIDEO
        folder.mkdir()
        token = result["words"]
        self.assertFalse(wordtimes.adopt(token, str(folder), "0:00\nCompletely different", "en")["kept"])
        panel = "1\n00:00:05,600 --> 00:00:07,000\nHi, my name is Naomi.\n"
        self.assertTrue(wordtimes.adopt(token, str(folder), panel, "en")["kept"])
        doc = json.loads((folder / "wordtimes.json").read_text())
        self.assertEqual(doc["atoms"][1]["start"], 6)

    def test_language_order_translation_and_scripts(self):
        player = json.loads((fixture.FIX / "player.json").read_text())
        rows = player["captions"]["playerCaptionsTracklistRenderer"]["captionTracks"]
        for lang, name in (("fa", "فارسی"), ("ja", "日本語")):
            rows.append(dict(rows[0], languageCode=lang, vssId="." + lang, name={"simpleText": name}))
        rows.append(dict(rows[0], baseUrl=rows[0]["baseUrl"] + "&tlang=fr", languageCode="fr"))
        with patch.object(yt, "_list", return_value=yt._tracks(player, fixture.VIDEO)):
            tracks = yt.subtitles(fixture.VIDEO, "ja")["tracks"]
        self.assertEqual([t["id"] for t in tracks], [".ja", ".en", ".fa", "a.en"])
        for value in ["فارسیِ من", "日本語の字幕"]:
            raw = json.dumps({"events": [{"tStartMs": 50, "dDurationMs": 600, "segs": [{"utf8": value}]}]})
            caps, words = yt._transcript(raw.encode())
            self.assertEqual(caps, [{"start": 0.05, "text": value}])
            self.assertEqual(words, [])

    def test_no_captions_changed_refused_and_unsafe_answers(self):
        self.assertEqual(yt.subtitles("NoCaptions0", "en"), {"tracks": []})
        with self.assertRaisesRegex(yt.Unavailable, "public player data"):
            yt.subtitles("Changed0000", "en")
        with self.assertRaisesRegex(yt.Unavailable, "no longer available"):
            yt.subtitles(fixture.VIDEO, "en", "https://other.test/")
        player = json.loads((fixture.FIX / "player.json").read_text())
        rows = player["captions"]["playerCaptionsTracklistRenderer"]["captionTracks"]
        rows[0]["baseUrl"] = "https://other.test/api/timedtext?v=" + fixture.VIDEO
        with self.assertRaisesRegex(yt.Unavailable, "could not read"):
            yt._tracks(player, fixture.VIDEO)
        with patch.object(yt, "_signed_track", return_value=b""):
            with self.assertRaisesRegex(yt.Unavailable, "did not make"):
                yt.subtitles(fixture.VIDEO, "en", ".en")

    # -- the EU consent interstitial (review item 1)
    def test_the_watch_page_is_asked_with_the_consent_cookie(self):
        yt.subtitles(fixture.VIDEO, "en")
        self.assertEqual(fixture.CALLS, [("/watch", "SOCS=CAI"), ("/youtubei/v1/player", None)])

    def test_a_consent_page_that_still_comes_is_said_in_words(self):
        with self.assertRaises(yt.Unavailable) as caught:
            yt.subtitles("Consent0000", "en")
        self.assertEqual(str(caught.exception), yt.CONSENT)
        self.assertEqual(caught.exception.status, 502)
        self.assertEqual([c for _, c in fixture.CALLS], ["SOCS=CAI", "CONSENT=YES+cb.20210328-17-p0.en+FX+417"])

    def test_a_consent_page_answered_once_with_its_v_value_gives_the_tracks(self):
        tracks = yt.subtitles("ConsentOnce", "en")["tracks"]
        self.assertEqual([t["id"] for t in tracks], [".en", "a.en"])

    def test_tracks_come_from_the_android_player_and_a_choice_costs_one_read(self):
        yt.subtitles(fixture.VIDEO, "en")
        fixture.CALLS.clear()
        self.assertEqual(yt.subtitles(fixture.VIDEO, "en", ".en")["lines"], 3)
        self.assertEqual([p for p, _ in fixture.CALLS], ["/api/timedtext"])

    def test_the_web_list_stands_in_when_the_android_player_refuses(self):
        tracks = yt.subtitles("AndroidNo00", "en")["tracks"]
        self.assertEqual([t["id"] for t in tracks], [".en", "a.en"])
        with self.assertRaisesRegex(yt.Unavailable, "did not make"):    # its web timedtext is the empty 200
            yt.subtitles("AndroidNo00", "en", ".en")

    # -- one deadline for every read (review item 2)
    def test_every_read_of_one_request_shares_one_deadline(self):
        seen = []

        def slow(url, video, data=None, deadline=None, cookie=None):
            seen.append(deadline)
            yt._left(deadline)                  # the real reader refuses to start after the deadline
            time.sleep(0.3)
            return fixture.read(url, video, data, deadline, cookie)
        with patch.object(yt, "_read", slow), patch.object(yt, "BUDGET", 0.5):
            started = time.monotonic()
            with self.assertRaises(yt.Unavailable) as caught:
                yt.subtitles(fixture.VIDEO, "en", ".en")    # watch + player + timedtext = 0.9 s > 0.5 s
        self.assertEqual(str(caught.exception), yt.TIMEOUT)
        self.assertLess(time.monotonic() - started, 0.8)
        self.assertEqual(len(set(seen)), 1)
        with patch.object(yt, "_read", lambda *a, **k: seen.append(k["deadline"]) or fixture.read(*a, **k)):
            seen.clear()
            yt._list_clear()
            before = time.monotonic()
            yt.subtitles(fixture.VIDEO, "en")
        self.assertEqual(len(set(seen)), 1)
        self.assertAlmostEqual(seen[0] - before, 20, delta=1)

    def test_a_silent_server_is_cut_at_the_deadline(self):
        quiet = socket.socket()
        quiet.bind(("127.0.0.1", 0))
        quiet.listen(4)                  # accepts the connection and never says a word
        self.addCleanup(quiet.close)
        port = quiet.getsockname()[1]
        found = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", port))]
        with patch.object(yt.socket, "getaddrinfo", lambda *a, **k: found):
            started = time.monotonic()
            with self.assertRaises(yt.Unavailable) as caught:
                REAL_READ(yt.ORIGIN + "/watch?v=" + fixture.VIDEO, fixture.VIDEO, deadline=time.monotonic() + 1)
        self.assertEqual(str(caught.exception), yt.TIMEOUT)
        self.assertLess(time.monotonic() - started, 1.6)

    def test_a_name_lookup_that_hangs_or_fails_has_its_own_words(self):
        hang = threading.Event()
        self.addCleanup(hang.set)
        with patch.object(yt.socket, "getaddrinfo", lambda *a, **k: hang.wait(10) and []):
            started = time.monotonic()
            with self.assertRaises(yt.Unavailable) as caught:
                REAL_READ(yt.ORIGIN + "/watch?v=x", "x", deadline=time.monotonic() + 0.5)
        self.assertEqual(str(caught.exception), yt.TIMEOUT)
        self.assertLess(time.monotonic() - started, 1.2)

        def no_name(*a, **k):
            raise socket.gaierror(socket.EAI_NONAME, "Name or service not known")
        with patch.object(yt.socket, "getaddrinfo", no_name):
            with self.assertRaises(yt.Unavailable) as caught:
                REAL_READ(yt.ORIGIN + "/watch?v=x", "x", deadline=time.monotonic() + 5)
        self.assertEqual(str(caught.exception), yt.NO_NAME)

    def test_a_refused_connection_is_not_called_a_timeout(self):
        closed = socket.socket()
        closed.bind(("127.0.0.1", 0))
        port = closed.getsockname()[1]
        closed.close()
        found = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", port))]
        with patch.object(yt.socket, "getaddrinfo", lambda *a, **k: found):
            with self.assertRaises(yt.Unavailable) as caught:
                REAL_READ(yt.ORIGIN + "/watch?v=x", "x", deadline=time.monotonic() + 5)
        self.assertEqual(str(caught.exception), yt.UNREACHABLE)

    # -- the parser (review items 3, 4, 5)
    def srv3(self, body):
        return ('<?xml version="1.0" encoding="utf-8" ?><timedtext format="3"><body>%s</body></timedtext>'
                % body).encode()

    def test_styled_person_made_srv3_keeps_all_of_its_text(self):
        caps, words = yt._transcript(self.srv3('<p t="0" d="1000">Hello <s p="1">world</s> again</p>'))
        self.assertEqual(caps, [{"start": 0, "text": "Hello world again"}])
        self.assertEqual(words, [])
        caps, _ = yt._transcript(self.srv3('<p t="0" d="1000"><s p="1">Hello</s> <s p="2">world</s></p>'))
        self.assertEqual(caps[0]["text"], "Hello world")

    def test_timed_words_keep_text_outside_their_s(self):
        caps, words = yt._transcript(self.srv3('<p t="1000" d="1000">Oh <s>yes</s><s t="400"> indeed</s></p>'),
                                     automatic=True)
        self.assertEqual(caps[0]["text"], "Oh yes indeed")
        self.assertEqual([(w["text"].strip(), w["start"]) for w in words], [("Oh", 1.0), ("yes", 1.0), ("indeed", 1.4)])

    def test_a_line_break_inside_a_cue_is_a_space(self):
        caps, _ = yt._transcript(self.srv3('<p t="0" d="1000">one<br/>two</p><p t="1000" d="900"><s>three</s><br/><s t="300">four</s></p>'))
        self.assertEqual([c["text"] for c in caps], ["one two", "three four"])

    def test_format_one_text_is_unescaped_once_more(self):
        raw = b'<?xml version="1.0" encoding="utf-8" ?><transcript><text start="1.5" dur="2">I&amp;#39;m &amp;quot;here&amp;quot; &amp;amp; there</text></transcript>'
        caps, _ = yt._transcript(raw)
        self.assertEqual(caps, [{"start": 1.5, "text": 'I\'m "here" & there'}])

    # -- words of their own (review item 6) and the answer's status (item 9)
    def test_word_time_faults_say_what_they_are(self):
        with patch.object(wordtimes, "sync", side_effect=ValueError("that transcript has too many words to time")):
            with self.assertRaisesRegex(yt.Unavailable, "more words than Parseh can keep times for"):
                yt.subtitles(fixture.VIDEO, "en", "a.en")
        with patch.object(wordtimes, "hold", side_effect=OSError(28, "No space left on device")):
            with self.assertRaises(yt.LocalFault) as caught:
                yt.subtitles(fixture.VIDEO, "en", "a.en")
        self.assertEqual(str(caught.exception), "Parseh could not save the word times of these subtitles: No space left on device.")
        self.assertEqual(caught.exception.status, 500)

    def test_the_route_answers_502_for_youtube_and_400_for_a_bad_request(self):
        class H:
            def __init__(self, body):
                self._raw, self.sent = json.dumps(body).encode(), []

            def send_json(self, obj, code=200):
                self.sent.append((code, obj))
        for body, code, words in [({"url": "Changed0000", "lang": "en"}, 502, "public player data"),
                                  ({"url": "Consent0000", "lang": "en"}, 502, "cookie-consent"),
                                  ({"url": fixture.VIDEO, "lang": "en", "track": "gone"}, 400, "no longer available"),
                                  ({"lang": "en"}, 400, "address first"),
                                  ({"url": fixture.VIDEO, "lang": "en"}, 200, "")]:
            h = H(body)
            ytpages.api_subtitles(h)
            self.assertEqual(h.sent[0][0], code, body)
            self.assertIn(words, h.sent[0][1].get("error", ""), body)


class Stamps(unittest.TestCase):
    """A same-size replacement within one mtime tick still changes the stamp (review item 10)."""

    def replace_same(self, path, text):
        path = Path(path)
        st = path.stat()
        self.assertEqual(len(text.encode()), st.st_size)
        fresh = path.with_name(path.name + ".new")
        fresh.write_text(text)
        os.utime(fresh, ns=(st.st_atime_ns, st.st_mtime_ns))     # a coarse clock: the same tick
        os.replace(fresh, path)
        self.assertEqual((path.stat().st_size, path.stat().st_mtime_ns), (st.st_size, st.st_mtime_ns))

    def test_video_stamp(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "video.json")
            Path(p).write_text('{"title": "a"}')
            before = ytpages._stamp(p)
            self.replace_same(p, '{"title": "b"}')
            self.assertNotEqual(ytpages._stamp(p), before)

    def test_deck_schedule_stamp(self):
        sys.path.insert(0, str(ROOT / "markdown" / "app"))
        import decks
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "items").mkdir()
            p = Path(d) / "items" / "one.json"
            p.write_text('{"id": "one"}')
            before = decks._schedule_stamp(Path(d))
            self.replace_same(p, '{"id": "two"}')
            self.assertNotEqual(decks._schedule_stamp(Path(d)), before)

    def test_hub_language_after_a_same_size_edit(self):
        sys.path.insert(0, str(ROOT / "markdown" / "app"))
        import store
        with tempfile.TemporaryDirectory() as d:
            meta = Path(d) / "meta.json"
            meta.write_text('{"target": "fa"}')
            with patch.object(store, "_doc_dirs", lambda: [Path(d)]):
                self.assertEqual(store.hub_docs(), [{"target": "fa"}])
                self.assertEqual(store.hub_docs(), [{"target": "fa"}])     # cached under a settled stamp
                # reading may complete a legacy meta.json: change only the language in what is there
                self.replace_same(meta, meta.read_text().replace('"fa"', '"ja"'))
                self.assertEqual(store.hub_docs(), [{"target": "ja"}])


if __name__ == "__main__":
    unittest.main()
