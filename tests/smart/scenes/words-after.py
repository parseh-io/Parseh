# SPDX-License-Identifier: GPL-3.0-or-later
"""THE STUDY PAGE'S SENTENCE and what helps AFTER THE ANSWER, over tests/words_after_harness.py's tree (six pairs, an Italian,
a Persian and a Japanese dictionary, an Italian-English corpus of sentences somebody translated), with the tests'
made-up translators: one that runs on the computer (it-en), one that runs in the page.  The linked computer is a stand-in at
lib/syncjobs.py's doors: it reads a sentence two seconds after it is asked, or says nothing."""
import os
import time
from pathlib import Path

import scene as sc
from scene import scene, shelf

FIXED = str(Path(sc.__file__).resolve().parents[1] / "fixtures" / "translators" / "%s.py")
SENT = "Il cane dorme sul divano rosso."
OTHER = {"fa-en": "نان", "en-fa": "bread", "ja-en": "パン"}        # a word of the pair not asked, that moves the pair's draw


@shelf("words-after")
def tree(tree):
    import words_after_harness
    import words_harness
    import words_sentence_harness
    words_harness.point(tree)
    words_sentence_harness.build(tree)
    import corpus
    words_after_harness.corpus_at(corpus.path_for("it", "en"))


def W():
    return sc.LOADED["words"]


def stand(s, app=False, translator="fixedline", linked=None):
    os.environ["PARSEH_TRANSLATORS"] = FIXED % translator if translator else ""
    W().stand(s, app)
    import getmt
    import translators
    translators.MT_DIR = getmt.MT_DIR = str(s.tree / "mt")
    getmt.ENGINE_DIR = str(s.tree / "mt" / "engine")
    if translator == "pageline":
        d = os.path.join(translators.MT_DIR, "pageline")
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "it-en"), "w").write("made up\n")
    if linked:
        computer(s, linked)
    return s


def computer(s, how):
    """study-pc, linked: `how` "reads", "accepts nothing", "silent"."""
    import syncjobs
    jobs = {}
    syncjobs._partners = lambda: [{"id": "pc", "name": "study-pc"}]
    syncjobs.switches = lambda: {"send": True, "accept": False}
    syncjobs._CAPS["pc"] = {"at": time.time() + 10 ** 6, "name": "study-pc",
                            "caps": {"accepts": how != "accepts nothing", "translate": ["it-en"]}}

    def ask(kind, args, title, **more):
        jobs["j%d" % len(jobs)] = {"kind": kind, "at": time.time(), "args": args, "to": more.get("prefer")}
        return {"id": "j%d" % (len(jobs) - 1)}

    def view(i):
        j = jobs.get(i)
        if j is None:
            return None
        done = how == "reads" and time.time() - j["at"] >= 2
        out = {"kind": "translate", "state": "cancelled" if j.get("off") else "done" if done else "waiting", "prefer_name": "study-pc"}
        if done:
            out["result"] = {"text": "THE LINE OF STUDY-PC", "by": {"name": "The computer's translator", "reliability": "ITS OWN CAUTION."}}
        return out
    syncjobs.ask, syncjobs.view = ask, view
    syncjobs.cancel = lambda i: jobs[i].update(off=True)
    syncjobs.forget_result = lambda i: jobs[i]["args"].pop("text", None)
    sc.LOADED["words"].later("the jobs")(lambda: [dict(j, at=0) for j in jobs.values()])


def fresh(s, p):
    d = s.tree / "words" / p / "schedule"
    for f in d.glob("*.json") if d.is_dir() else ():
        f.unlink()


def kept(head, k):
    return dict(W().mature(head, k), form1={"on": True, "at": W().OLD})


def seed(head, k):
    m = W().mature(head, k + 1)
    m["state"]["due"] = "2099-01-01T09:00:00+00:00"
    return m


def draw(s, p, key, want, how="mature", **changes):
    """The study page of `p` opens on `key` with the exercise wanted: `how` it stands (mature, learning, kept), or new."""
    fresh(s, p)
    W().settings(s, p, **dict({"build_sentence": None, "typed": None}, **changes))
    if how != "new":
        r = W().drawn(s, p, key, want, {"mature": W().mature, "learning": W().learning, "kept": kept}[how])
    else:
        for k in range(60):
            W().put(s, p, OTHER[p], seed(OTHER[p], k))
            r = W().nxt(s, p)
            if r.get("unit") == key and want(r):
                break
        else:
            raise AssertionError("%s %s: the wanted exercise is never drawn" % (p, key))
    s.note("drawn", {k: v for k, v in r.items() if k not in ("html", "line")})


def at(name, p, set_up, path="study", app=False, **more):
    for a in (False, True)[:2 if app else 1]:
        def go(s, a=a):
            stand(s, a, **more)
            if set_up:
                set_up(s)
            s.opens("/words/%s/%s" % (p, path))
        scene("words-after/" + ("app/" if a else "") + name, shelf="words-after")(go)


def form(n, text=None):
    return lambda r: r.get("form") == n and r.get("sentence_view") and (text is None or text in r["sentence_view"]["text"])


for f, how, ch in ((5, "mature", {"direction": "comprehension"}), (1, "kept", {"direction": "production"}), (2, "learning", {"direction": "production"}),
                   (3, "mature", {"direction": "production", "build_sentence": True, "typed": False}),
                   (4, "mature", {"direction": "production", "build_sentence": False, "typed": True})):
    at("it-en %d" % f, "it-en", lambda s, f=f, how=how, ch=ch: draw(s, "it-en", "cane", form(f, SENT if f in (1, 2, 5) else "tutta" if f == 4 else None), how, **ch), app=f in (1, 5))
for f, how, ch in ((5, "new", {"direction": "comprehension"}), (1, "new", {"direction": "production"}), (2, "learning", {"direction": "production"})):
    at("fa-en %d" % f, "fa-en", lambda s, f=f, how=how, ch=ch: draw(s, "fa-en", "سگ", form(f, "خانه" if f == 5 else None), how, **ch))
for f, ch in ((5, {"direction": "comprehension"}), (1, {"direction": "production"})):
    at("en-fa %d" % f, "en-fa", lambda s, f=f, ch=ch: draw(s, "en-fa", "dog", form(f), "new", **ch))
at("ja-en 5", "ja-en", lambda s: draw(s, "ja-en", "犬", form(5), "new", direction="comprehension"))
at("no translation", "en-it", lambda s: draw(s, "en-it", "window", lambda r: r["form"] in (1, 2), direction="production"))
C = {"direction": "comprehension"}
at("a computer reads", "it-en", lambda s: draw(s, "it-en", "cane", form(5, SENT), **C), app=True, translator="pageline", linked="reads")
at("a computer accepts nothing", "it-en", lambda s: draw(s, "it-en", "cane", form(5, SENT), **C), app=True, translator="pageline", linked="accepts nothing")
at("a computer says nothing", "it-en", lambda s: draw(s, "it-en", "cane", form(5, SENT), **C), app=True, translator="pageline", linked="silent")


def two_persian(s):
    """Two words due, so that a second answer comes."""
    draw(s, "fa-en", "سگ", form(5), "mature", **C)
    m = W().mature("نان", 1)
    m["state"]["due"] = "2026-01-14T09:00:00+00:00"
    W().put(s, "fa-en", "نان", m)
    W().drawn(s, "fa-en", "سگ", form(5))


at("no translator", "fa-en", two_persian)
at("types", "it-en", None, "")
at("only typed", "it-en", lambda s: W().settings(s, "it-en", full_sentence=False, build_sentence=False, direction="production", types_off=[
    "meaning", "bank", "word", "word_meaning", "picture_word", "picture_choice", "picture_name", "match", "match_pictures"]))
at("recall, its pair", "en-it", None, "")


def recall(p, key):
    def go(s):
        W().settings(s, p, practice="recall")
        draw(s, p, key, lambda r: r["form"] == 9, practice="recall")
    return go


at("recall", "en-it", recall("en-it", "run"), app=True)
at("recall en-fa", "en-fa", recall("en-fa", "dog"))
