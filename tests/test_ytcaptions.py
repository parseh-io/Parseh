# SPDX-License-Identifier: GPL-3.0-or-later
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / f) for f in ("youtube/lib", "lib", "tests")]
import ytcaptions as yt
import ytpages
import ytcaptions_fixture as fixture
import wordtimes


class Subtitles(unittest.TestCase):
    def setUp(self):
        yt._list.cache_clear()
        self.addCleanup(yt._list.cache_clear)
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
        with patch.object(yt, "_list", return_value=(yt._tracks(player, fixture.VIDEO), None)):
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


if __name__ == "__main__":
    unittest.main()
