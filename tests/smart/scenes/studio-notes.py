# SPDX-License-Identifier: GPL-3.0-or-later
"""The page a document starts as, in each language (page/studio-notes.mjs, page/studio-export-words.mjs): all have notes."""
import os
import re

from scene import scene

STARTERS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "markdown", "exlex", "starters")
for code in sorted(f[:-3] for f in os.listdir(STARTERS) if f.endswith(".md")):
    @scene("studio/notes: a document in " + code)
    def at(s, code=code):
        os.environ["PATH"] = ""
        s.door()
        with open(os.path.join(STARTERS, code + ".md"), encoding="utf-8") as f:
            text = re.sub(r"^@\[[^\n]*\]\(https?://[^\n]*$", "", f.read(), flags=re.M)        # its film is another computer's
        one = s.doors.post("/studio/api/docs", {"markdown": text}).json["meta"]["id"]
        s.note("file", "/studio/download/%s/html" % one)
        s.opens("/studio/doc/" + one)
