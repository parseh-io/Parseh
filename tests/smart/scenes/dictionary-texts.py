# SPDX-License-Identifier: GPL-3.0-or-later
"""TEXTS KEPT ON THE SHELF, GLOSSED BY PARSEH (lib/texts.py): an Italian one of two sentences, one of whose chunks Parseh was not
sure of, one it was, one a review has settled; a Persian and an Arabic one with their line in our letters."""
from scene import scene


def texts_of(s, app):
    import test_glossdoubt as D
    import texts
    s.door(app=app)
    silent, some = D.doubt(silent=True), D.doubt()
    kept = {"it": ("Il gatto dorme. Il cane abbaia.", {
        "Il gatto dorme.": [{"fa": "Il gatto", "en": "the cat"}, {"fa": "dorme.", "en": "is asleep", "voc": r"\dw{dormire}{} to sleep", "doubt": silent}],
        "Il cane abbaia.": [{"fa": "Il cane", "en": "the dog", "doubt": some}, {"fa": "abbaia.", "en": "barks", "doubt": silent, "reviewed": {"by": "x", "outcome": "kept", "dv": 1}}]}),
        "fa": ("او رفت.", {"او رفت.": [{"fa": "او رفت.", "tr": "u raft.", "en": "He left."}]}),
        "ar": ("ذهب الولد.", {"ذهب الولد.": [{"fa": "ذهب الولد.", "tr": "dhahaba l-waladu.", "en": "The boy left."}]})}
    for code, (text, sentences) in kept.items():
        t = s.doors.post("/texts/api/new", {"text": text, "code": code, "gloss": "en", "title": code}).json["text"]
        s.note(code, "/texts/%s/%s/" % (t["folder"], t["id"]))
        for sentence, chunks in sentences.items():
            texts.keep_sentence(code, "en", sentence, {"chunks": chunks, "by": "parseh"}, None)
    s.opens(s.notes["it"])


@scene("dictionary-texts")
def computer(s):
    texts_of(s, False)


@scene("dictionary-texts/the app")
def app(s):
    texts_of(s, True)
