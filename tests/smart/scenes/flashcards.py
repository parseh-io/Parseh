# SPDX-License-Identifier: GPL-3.0-or-later
"""Flashcards on a studio document's page, in its editor, in a deck and in an exported file: which side is shown first,
and on which side the example, the notes and the source are.  The cards say in every field what the field is."""
import json
import shutil
from pathlib import Path

from scene import scene, shelf

# in the order of the page: tests/smart/page/flashcards-sides.mjs CARDS names them the same
EN = {
    "random": "card-type: vocab\ntarget: [wound]{tl}\nreading: waund\nmeaning: turned a key\ncontext: she wound the clock\n"
              "notes: past of wind\nsource: Oxford\ndirection: both-random",
    "mixed": "card-type: vocab\ntarget: [coil]{tl}\nmeaning: a spiral\ncontext: a coil of rope\nnotes: also a verb\n"
             "source: Collins\nnotes-side: question\ndirection: both-random",
    "reverse": "card-type: vocab\ntarget: [door]{tl}\nmeaning: a way in\ncontext: open the door\nnotes: a noun\n"
               "source: Longman\ndirection: reverse",
    "asked": "card-type: vocab\ntarget: [gate]{tl}\nmeaning: a way through\ncontext: shut the gate\nnotes: a noun too\n"
             "source: Cambridge\ndirection: reverse\ncontext-side: question\nnotes-side: question\nsource-side: question",
    "forward": "card-type: vocab\ntarget: [wall]{tl}\nmeaning: a barrier\ncontext: a high wall\nnotes: of stone\n"
               "source: Merriam\ndirection: forward",
    "opposites": "card-type: opposites\ntarget: [hot]{tl}\nopposite: [cold]{tl}\nnotes: of weather\nsource: Roget\n"
                 "direction: both-random",
    "sound": "card-type: vocab\ntarget: [bell]{tl}\nmeaning: a ringing thing\nnotes: it rings\nfront-audio: audio/bell-word.mp3\n"
             "back-audio: audio/bell-meaning.mp3\ndirection: both-random",
    "jolly": "card-type: jolly\nfront-primary: front\nback-primary: back\nback-secondary: more\ndirection: both-random",
    "repeat": "card-type: vocab\ntarget: [clock]{tl}\nmeaning: a thing that tells the time\ndirection: both-repeat",
}
OTHERS = {
    "fa": ["card-type: vocab\ntarget: [کتاب]{tl}\ntransliteration: ketâb\nmeaning: a book\ncontext: یک کتاب = *a book*\n"
           "notes: plural کتاب‌ها\nsource: Dehkhoda\ndirection: reverse",
           "card-type: vocab\ntarget: [سلام]{tl}\nmeaning: hello\ncontext: سلام دوست من\nnotes: a greeting\nsource: Dehkhoda\n"
           "direction: both-random",
           "card-type: vocab\ntarget: [باران]{tl}\nmeaning: rain\ndirection: both-repeat"],
    "ja": ["card-type: vocab\ntarget: [猫]{tl}\nreading: ねこ\nmeaning: cat\ncontext: 猫が好きです。\nnotes: a pet\nsource: Jisho\n"
           "direction: reverse",
           "card-type: vocab\ntarget: [犬]{tl}\nreading: いぬ\nmeaning: dog\ndirection: both-random"],
    "zh": ["card-type: vocab\ntarget: [谢谢]{tl}\ntransliteration: xièxie\nmeaning: thanks\ndirection: both-random"],
}
PARTS = ("card-type: vocab\ntarget: [stem]{tl}\nmeaning: a root\ncontext: [[un[break]{crimson}able]]\n"
         "notes: coloured in parts\ndirection: both-random")
BAD = "card-type: vocab\ntarget: [lamp]{tl}\nmeaning: a light\nnotes: it shines\nnotes-side: banana"


def every():
    """A card for each set of the extras said to be `question`, every field naming itself."""
    own = {"vocab": "target: WORD\nreading: READING\ntransliteration: TRANSLIT\nmeaning: MEANING\n",
           "opposites": "target: WORD\nreading: READING\ntransliteration: TRANSLIT\nopposite: OPPOSITE\n"
                        "opposite-reading: OREADING\nopposite-transliteration: OTRANSLIT\n"}
    for kind, keys in (("vocab", ("context", "notes", "source")), ("opposites", ("notes", "source"))):
        for mask in range(1 << len(keys)):
            asked = [k for i, k in enumerate(keys) if mask >> i & 1]
            yield {"kind": kind, "asked": [k.upper() for k in asked], "keys": [k.upper() for k in keys]}, (
                "card-type: %s\n%s" % (kind, own[kind]) + "".join("%s: %s\n" % (k, k.upper()) for k in keys)
                + "".join("%s-side: question\n" % k for k in asked) + "direction: both-random")


def doc(title, target, cards):
    return "---\ntitle: %s\ntarget: %s\nlang: en\n---\n\n" % (title, target) + "\n".join(
        ":::exercise flashcard\n%s\n:::\n" % c for c in cards)


@shelf("flashcards")
def tree(tree):
    from door import Door
    d = Door(tree)
    import store

    def made(path, body):
        r = d.post(path, body).json
        assert r.get("ok", True), r
        return r
    docs = {"en": doc("Sides", "en", EN.values()), "parts": doc("A word in parts", "en", [PARTS]),
            "bad": doc("A side that is neither", "en", [BAD]), "every": doc("Every combination", "en", [c for _, c in every()]),
            **{k: doc("Sides " + k, k, v) for k, v in OTHERS.items()}}
    said = {"docs": {k: made("/studio/api/docs", {"markdown": md})["meta"]["id"] for k, md in docs.items()},
            "every": [c for c, _ in every()], "decks": {}, "items": {}}
    for name, cards in (("random", [EN["random"]]), ("reverse", [EN["reverse"]])):
        path = made("/exercises/api/decks", {"name": name + " deck", "lang": "en"})["deck"]["path"]
        said["decks"][name] = path
        said["items"][name] = [i["id"] for c in cards for i in made(
            "/exercises/api/decks/%s/items" % path, {"markdown": ":::exercise flashcard\n%s\n:::" % c})["items"]]
    for word in ("word", "meaning"):                    # the recordings its card names
        to = store.doc_dir(said["docs"]["en"]) / "audio" / ("bell-%s.mp3" % word)
        to.parent.mkdir(exist_ok=True)
        shutil.copy(Path(__file__).parents[2] / "fixtures/studio/audio/audio/greeting.mp3", to)
    (tree / "seeded.json").write_text(json.dumps(said, ensure_ascii=False), encoding="utf-8")


def at(name, path):
    @scene("flashcards/" + name, shelf="flashcards")
    def stands(s):
        s.door()
        m = s.made()
        for k, v in m.items():
            s.note(k, v)
        s.opens(path(m))


for which in ("en", "fa", "ja", "zh", "parts", "every"):
    at(which, lambda m, w=which: "/studio/doc/%s" % m["docs"][w])
at("editor", lambda m: "/studio/doc/%s/edit" % m["docs"]["en"])
at("editor, a side that is neither", lambda m: "/studio/doc/%s/edit" % m["docs"]["bad"])
for deck in ("random", "reverse"):
    at("study " + deck, lambda m, d=deck: "/exercises/deck/%s/study" % m["decks"][d])
at("cram random", lambda m: "/exercises/deck/%s/cram#all" % m["decks"]["random"])
at("deck reverse", lambda m: "/exercises/deck/%s" % m["decks"]["reverse"])
