# SPDX-License-Identifier: GPL-3.0-or-later
"""The Dictionary door (lib/dictdoor.py, lib/dictdoor.js), over the small dictionaries of tests/dictdoor_harness.py.

"words"         Persian, Italian and Arabic, each in its own language and into English; Italian read in its sentence by a
                stand-in analyzer; a written database of two Persian rows; no translator.
"translated"    the same, with a translator on this computer (its program a stand-in: "T:" before what it is given).
"glossed before" the same, and an English definition glossed by an older Parseh.
"reviewed"      the same as "translated", and casa's two texts glossed, one chunk of them doubtful.
"long"          دست with 72 longer entries, دستار with four entries of its own, a definition with wiki markup left in it.
"glossed"       "long", its two definitions glossed by the dictionary alone.
"sent"          "long" on a device paired with a computer that glosses."""
import json
from urllib.parse import quote

from scene import scene

ASKED = []


def some(tree):
    import dictdoor_harness as H
    H.fixture(tree / "dict")
    H.bilingual_fixture(tree / "dict")
    H.written_fixture(str(tree / "written"))


def long(tree):
    import dictdoor_harness as H
    import owndict
    H.bilingual_fixture(tree / "dict")
    w = owndict.Writer(str(tree / "dict" / "fa.own.wiktionary.db"), "fa")
    w.add({"word": "دست", "pos": "noun", "page": "دست", "senses": [{"gloss": "__NOTITLECONVERT__ بخش انتهایی بالاتنه."}, {"gloss": "یک دور از بازی."}]})
    for i in range(72):
        w.add({"word": "دست واژه%s" % "".join("ابپتثجچحخد"[int(c)] for c in "%02d" % i), "kind": "idiom", "senses": [{"gloss": "معنی."}]})
    for i in range(4):
        w.add({"word": "دستار", "pos": "noun", "page": "دستار %d" % i, "senses": [{"gloss": "معنی %d." % i}]})
    w.close(H._meta("fa.wiktionary", "Persian Wiktionary"))


def translator():
    """quickmt with its program a stand-in, installed for every pair; what it is asked, in ASKED."""
    import getquickmt as Q
    Q.can = Q.available = lambda a, b: True

    def translate(a, b, texts, *_a, **_k):
        ASKED.append([a, b, list(texts)])
        return ["T:" + x for x in texts]
    Q.translate = translate


def first(s, code, word, source):
    r = s.doors.get("/dictionary/api/search?lang=%s&q=%s" % (code, quote(word))).json
    return next(g for g in r["groups"] if g["source"] == source)["entries"][0]["id"]


def door(name, fill, then=None, app=False):
    @scene("dictionary-door/" + name)
    def at(s):
        import analyzer
        import dictdoor_harness as H
        s.door(fill, app=app)
        analyzer.reset((H.StandIn(("it",), H.SENTENCE_RULES),))
        if then:
            then(s)
        s.opens("/dictionary/")

    @at.later("what the translator was asked")
    def asked(_s):
        return list(ASKED)

    @at.later("the review's folder")
    def folder(s):
        got, = [p for p in (s.tree / "review").rglob("chunks.jsonl")]
        return {"first": json.loads(got.read_text(encoding="utf-8").split("\n")[0]), "skill": (got.parent / "skill" / "SKILL.md").is_file()}

    @at.later("an assistant answers")
    def answers(s):
        got, = [p for p in (s.tree / "review").rglob("chunks.jsonl")]
        c = json.loads(got.read_text(encoding="utf-8").split("\n")[0])
        (got.parent / "answers.jsonl").write_text(json.dumps({"id": c["id"], "fa": c["fa"], "en": "meant to be lived in", "class": "free"}) + "\n", encoding="utf-8")
    return at


def reviewed(s):
    import dictdoor_harness as H
    import glossreview
    translator()
    glossreview.STORE = str(s.tree / "review")
    H.seed_review(s.tree)


def glossed(s):
    import texts
    for x in ("__NOTITLECONVERT__ بخش انتهایی بالاتنه.", "یک دور از بازی."):
        texts.keep_sentence("fa", "en", x, {"chunks": [{"fa": x, "en": "made up"}], "by": "parseh", "made": {"levels": ["dictionary"]}},
                            "dictionary:" + first(s, "fa", "دست", "fa.wiktionary"))


def before(s):
    """What a Parseh before 2026-12-30 glossed of an English definition, for a reader of Italian."""
    import texts
    translator()
    texts.keep_sentence("en", "it", "to become", {"chunks": [{"fa": "to become", "en": "GLOSSED BEFORE"}], "by": "parseh", "made": {"levels": ["dictionary"]}},
                        "dictionary:" + first(s, "fa", "شدن", "fa.bilingual"))


def paired(s):
    """One paired computer, awake, that glosses: what it can is stood in, the queue is Parseh's own."""
    import syncjobs as J
    pc = {"id": "aaaa1111", "name": "the desktop", "reachable": True}
    J.switches = lambda: {"send": True, "accept": False}
    J._partners = lambda: [dict(pc)]
    J.who_can = lambda kind, args: [dict(pc, can=True)]
    J.capabilities = lambda pid=None: {"accepts": True, "reader": True}
    J._CAPS = {"aaaa1111": {"at": 9e12, "caps": {"accepts": True, "reader": True}}}


door("words", some)
door("translated", some, lambda s: translator())
door("glossed before", some, before)
door("reviewed", some, reviewed)
door("long", long)
door("glossed", long, glossed)
door("sent", long, paired, app=True)
