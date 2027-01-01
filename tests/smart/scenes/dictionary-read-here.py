# SPDX-License-Identifier: GPL-3.0-or-later
"""A Persian text of one sentence, with a dictionary that says how its words are read (tests/fa_colloquial_dict.py)."""
from scene import scene


def text(s, app):
    import fa_colloquial_dict
    import texts
    s.door(app=app)
    (s.tree / "dict").mkdir(exist_ok=True)
    fa_colloquial_dict.build(str(s.tree / "dict" / "fa.db"))
    t = s.doors.post("/texts/api/new", {"text": "او رفت.", "code": "fa", "gloss": "en", "title": "fa"}).json["text"]
    texts.keep_sentence("fa", "en", "او رفت.", {"chunks": [{"fa": "او رفت.", "tr": "u raft.", "en": "He left."}], "by": "parseh"}, None)
    s.opens("/texts/%s/%s/" % (t["folder"], t["id"]))


for _app in (False, True):
    scene("dictionary-read-here" + ("/the app" if _app else ""))(lambda s, a=_app: text(s, a))
