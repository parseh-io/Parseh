# SPDX-License-Identifier: GPL-3.0-or-later
"""A FILM WITH NO SOUND, CALLED A RECORDING: only ffmpeg can say that there is none.  All the rest: fn/studio-audio.py, fn/exercises-store.py."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import audiofile
import store

FFMPEG = shutil.which("ffmpeg")


@unittest.skipUnless(FFMPEG, "no ffmpeg here to hear whether there is a sound")
class NoSoundTests(unittest.TestCase):
    def test_a_film_with_no_sound_is_refused_and_a_recording_kept(self):
        with tempfile.TemporaryDirectory() as td:
            lib = Path(td) / "library"
            lib.mkdir()
            self.addCleanup(store.use_library, store.use_library(lib))

            def made(name, *how):
                subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi", "-i", *how, str(Path(td) / name)], check=True)
                return (Path(td) / name).read_bytes()
            film = made("film.mp4", "testsrc=duration=1:size=64x48:rate=5", "-an", "-c:v", "mpeg4")
            tone = made("tone.m4a", "sine=frequency=440:duration=1", "-c:a", "aac")
            doc = store.create("---\ntitle: Cats\nlang: en\ntarget: fa\n---\n\nBody.\n")["id"]
            self.assertEqual(audiofile.kind(film, "film.mp3"), ".m4a", "by its first bytes it is an M4A")
            with self.assertRaises(store.StoreError) as caught:
                store.save_audio(doc, "film.mp3", film)
            self.assertEqual(str(caught.exception), "the recording holds no sound")
            d = store.doc_dir(doc) / "audio"
            self.assertEqual(sorted(p.name for p in d.iterdir()) if d.is_dir() else [], [], "nothing is left of it")
            self.assertEqual(store.save_audio(doc, "tone.m4a", tone), "tone.m4a", "one with sound in it is kept")
