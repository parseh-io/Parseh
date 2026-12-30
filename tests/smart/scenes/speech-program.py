# SPDX-License-Identifier: GPL-3.0-or-later
"""The shelf of fn/speech-program.py: what the programs around speech to text said on this computer (tests/speech_harness.py)."""
from scene import shelf


@shelf("speech-program")
def programs(tree):
    import speech_harness
    speech_harness.build(tree)
