# SPDX-License-Identifier: GPL-3.0-or-later
"""The studio's library, for its tags, for what cannot be downloaded and for what is uploaded (page/studio-library.mjs)."""
import base64
import io
import os
import zipfile

from scene import scene

DOCS = [("Birds of the river", "fa", ["birds", "river"]), ("Birds of the town", "fa", ["birds", "town"]), ("Fish of the river", "it", ["river"]), ("Stones", "ja", [])]


@scene("studio/library: four documents with tags")
def tagged(s):
    os.environ["PATH"] = ""
    d = s.door()
    s.note("ids", {title: d.post("/studio/api/docs", {"markdown": "---\ntitle: %s\ntarget: %s\n---\n\nText.\n" % (title, lang), "tags": tags}).json["meta"]["id"]
                   for title, lang, tags in DOCS})
    box = io.BytesIO()
    with zipfile.ZipFile(box, "w") as z:
        z.writestr("notes/bee.md", "---\ntitle: Bees\nlang: en\ntarget: fa\n---\n\nBuzz.\n")
        z.writestr("notes/crow.md", "# Crows\n\nCaw.\n")
        z.writestr("whole.md", "---\ntitle: Whole\nsubtitle:\nnote:\nlang: en\ntarget: fa\n---\n\n![a crane](images/crane.png)\n")
    s.note("zip", base64.b64encode(box.getvalue()).decode())
    s.opens("/studio/")
