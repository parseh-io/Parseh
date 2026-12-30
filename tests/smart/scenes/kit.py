# SPDX-License-Identifier: GPL-3.0-or-later
"""The device kit's page of samples (/m/__kit/, tests/devkit_samples.html), in the app mode."""
from scene import scene

at = lambda k: "/__drafts/" + k.replace(":", "%3A")
text = lambda s, words: s.doors.put(at("kit:draft"), {"value": {"text": words}})


@scene("kit")
def kit(s):
    s.door(app=True)
    s.opens("/m/__kit/")


@kit.later("another page writes the draft")
def other(s):
    text(s, "changed on the server meanwhile")


@scene("kit/older draft")
def older(s):
    kit.fn(s)
    text(s, "an older copy")
