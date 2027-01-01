# SPDX-License-Identifier: GPL-3.0-or-later
"""The reading help over a chunk nobody glossed, in the reader of a book and in the player (page/core-sources.mjs).

The fixture book and the fixture video, the video's first chunk without its vocabulary; a Persian dictionary of the words asked, a corpus of
a few sentences, both written here as lib/getdict.py and lib/getcorpus.py write theirs; and a translator that answers what the real model
answered (the real one: journey/core-translate.mjs)."""
import json
import re
import shutil
from pathlib import Path

from scene import scene, shelf

BOOK, VIDEO = "/books/persian/mini-fa/reader/", "fA6bK2mQ8sT"
WORDS = [("مثل", "mesl", "prep", "like", []), ("ایران", "irân", "name", "Iran", []), ("با", "bâ", "prep", "with", []), ("هم", "ham", "adv", "also, together", []),
         ("سلام", "salâm", "intj", "hello", []), ("کیلو", "kilo", "noun", "kilo", []),
         ("رسیدن", "residan", "verb", "to arrive", ["رسید", "رس"]), ("خواستن", "xâstan", "verb", "to want", ["می‌خواهم", "خواه", "خواست"])]
PAIRS = [("سلام، حال شما چطور است؟", "Hello, how are you?"), ("سلام دوست من", "Hello, my friend."), ("ایران کشور بزرگی است", "Iran is a large country."),
         ("او مثل برادرش است", "He is like his brother.")] + [("کتاب %s روی میز است" % n, "Book %s is on the table." % n) for n in "یک دو سه چهار پنج شش هفت هشت نه ده بیست سی چهل پنجاه".split()]
SAID = [("مثل", "Like in Iran, together"), ("جای", "Nowhere in the world do the wet and the dry burn together like in Iran."),
        ("سیب", "Hello, excuse me, how much is an apple?"), ("سلام", "Hello,")]
MARKS = re.compile("[\u064b-\u0652\u0670]")


def bare(text):
    return MARKS.sub("", text)


def said(text):
    """What the model said of a text: the sentence first, for a sentence holds its chunks."""
    t = bare(text)
    for part, english in (SAID[1], SAID[2], SAID[0], SAID[3]):
        if part in t:
            return english
    return "A sentence of the model."


@shelf("sources")
def tree(tree):
    import corpus
    import glossjob_harness
    import lookup
    tree = Path(tree)
    glossjob_harness.build(tree)
    ann = tree / "root/youtube/videos/persian" / VIDEO / "annotations.json"
    d = json.loads(ann.read_text(encoding="utf-8"))
    d["segments"][1]["chunks"][0]["voc"] = ""
    ann.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    shutil.copy(Path(__file__).parents[2] / "fixtures/studio/audio/audio/greeting.mp3", ann.parent / "media.mp3")
    (tree / "dict").mkdir(exist_ok=True)
    c = lookup.create(str(tree / "dict/fa.db"))
    for head, sound, pos, sense, forms in WORDS:
        at = c.execute("INSERT INTO entry (headword, translit, ipa, pos, sense) VALUES (?,?,'',?,?)", (head, sound, pos, sense)).lastrowid
        for form, note in [(head, "")] + [(f, "a form") for f in forms]:
            c.execute("INSERT INTO form (form, entry_id, note, roman, ipa) VALUES (?,?,?,'','')", (form, at, note))
    c.executemany("INSERT INTO meta (key, value) VALUES (?,?)", [("lang", "fa"), ("source", "a fixture"), ("licence", "none")])
    c.commit()
    c.close()
    (tree / "corpus").mkdir(exist_ok=True)
    c = corpus.create(str(tree / "corpus/fa-en.db"))
    df = {}
    for i, (a, b) in enumerate(PAIRS, 1):
        c.execute("INSERT INTO pair (id, src, dst) VALUES (?,?,?)", (i, a, b))
        for w in corpus.words_of("fa", a):
            c.execute("INSERT INTO tok (word, pair_id) VALUES (?,?)", (w, i))
            df[w] = df.get(w, 0) + 1
    c.executemany("INSERT INTO df (word, n) VALUES (?,?)", sorted(df.items()))
    c.executemany("INSERT INTO meta (key, value) VALUES (?,?)", [("source", "a fixture"), ("licence", "none"), ("pairs", str(len(PAIRS)))])
    c.commit()
    c.close()


def helped(s, opens):
    s.door()
    import translators
    here = lambda a, b: (a, b) == ("fa", "en")
    (Path(translators.MT_DIR)).mkdir(exist_ok=True)
    (s.tree / Path(translators.MT_DIR).relative_to(s.tree) / "synonyms.en.json").write_text('{"stem": 2, "synonyms": {}}', encoding="utf-8")
    translators.describe = lambda a, b: here(a, b) and {"provider": "model", "name": "The model", "source": "The model", "engine": "its engine", "licence": "none",
        "runs": "server", "from": a, "to": b, "needs": "", "join": " ", "sentences": False, "model": "fa-en", "built": "", "fallbacks": []} or None
    translators.translate = lambda _p, _a, _b, texts: [said(t) for t in texts]
    s.opens(opens)


@scene("core/sources, book", shelf="sources")
def book(s):
    helped(s, BOOK)


@scene("core/sources, video", shelf="sources")
def video(s):
    helped(s, "/youtube/v/%s" % VIDEO)


@scene("core/synonyms installed")
def synonyms(s):
    s.door()
    import getsyn
    Path(getsyn.OUT).relative_to(s.tree)
    Path(getsyn.OUT).parent.mkdir(parents=True, exist_ok=True)
    Path(getsyn.OUT).write_text(json.dumps({"source": "WordNet", "licence": "none", "built": "2026-01-02", "stem": 2, "synonyms": {"begin": ["start"], "start": ["begin"]}}), encoding="utf-8")
    s.opens("/settings/reading-help/")


def only(s, *kept):
    """`kept` of dictionary, sentences, translator; the written entries ship with Parseh, so they are always there."""
    import corpus
    import lookup
    import translators
    for what, where in (("dictionary", "dict/fa.db"), ("sentences", "corpus/fa-en.db")):
        here, away = s.tree / where, s.tree / (where + ".away")
        if (what in kept) != here.exists():
            (away if what in kept else here).rename(here if what in kept else away)
    was = s.__dict__.setdefault("_describe", translators.describe)
    translators.describe = was if "translator" in kept else lambda a, b: None
    return [lookup.available("fa"), corpus.available("fa", "en")]


for _sc in (book, video):
    for _kept in (("dictionary", "sentences", "translator"), ("sentences",), ("translator",), ()):
        _sc.later("installed: " + (", ".join(_kept) or "nothing"))(lambda s, kept=_kept: only(s, *kept))
