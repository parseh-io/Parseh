# SPDX-License-Identifier: GPL-3.0-or-later
"""The shelf of fn/speech-sound.py: recordings of every kind, written by this computer's ffmpeg, and what lib/audiofile.py read of them (tests/sound_harness.py)."""
from scene import shelf


@shelf("speech-sound")
def sounds(tree):
    import sound_harness
    sound_harness.build(tree)
