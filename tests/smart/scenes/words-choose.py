# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT TO STUDY, A MATCH, A COMPOUND ASKED (a0.8.1, a0.8.5), over tests/words_f_harness.py's tree: Spanish-English made by hand
(36 words, levels 1 to 3, the topic food, the video "Mi vídeo", pictograms), Arabic-English (six words of food with pictograms),
Persian and German of THE REAL BUILDER with دوست داشتن and anrufen."""
import json
import sqlite3

import scene as sc
from scene import scene, shelf

SYL = ["ma", "pe", "lo", "si", "ru", "ta", "no", "ve"]
WORDS = [SYL[(i - 1) // 8 % 8] + SYL[(i - 1) % 8] + ("" if i <= 8 else SYL[(i - 1) // 8]) for i in range(1, 37)]       # words_f_fixture.word_of
ARABIC = ["خبز", "ماء", "تفاح", "حليب", "أرز", "شاي"]


@shelf("words-f")
def tree(tree):
    import words_dicts_fixture
    import words_f_harness
    words_f_harness.build(tree)
    words_dicts_fixture.add_all(str(tree / "corpus" / "es-en.words.db"))


def W():
    return sc.LOADED["words"]


def stand(s, app=False):
    import words_f_harness
    W().stand(s, app)
    words_f_harness.shelf(s.tree)
    return s


def at(name, path, set_up=None, app=False):
    for a, n in ((False, "words-choose/" + name), (True, "words-choose/app/" + name))[:2 if app else 1]:
        def go(s, a=a):
            stand(s, a)
            if set_up:
                set_up(s)
            s.opens(path)
        scene(n, shelf="words-f")(go)


def choice(s, topic, levels, only=False):
    W().settings(s, "es-en", study_choice={"topic": topic, "levels": levels, "only": only})


def run_out(s):
    """food at level 3: its words met once each, none new and none due now."""
    choice(s, "food", [3])
    for w in WORDS[24:]:
        s.doors.post("/words/api/answer", W().pair("es-en", unit=w, outcome={"form": 1, "result": "right"}))


at("pair", "/words/es-en/", app=True)
at("run out", "/words/es-en/study", run_out)
at("old link", "/words/es-en/study?topic=food&levels=1")


def match(s, p, card, met, want=lambda r: r["form"] == 10):
    """A match drawn for `card`, the words `met` studied and not due."""
    for k in met:
        if k != card:
            m = W().mature(k, 2)
            m["state"]["due"] = "2027-12-01T09:00:00+00:00"
            W().put(s, p, k, m)
    for k in range(120):
        W().put(s, p, card, W().mature(card, k))
        r = W().nxt(s, p)
        if r.get("unit") == card and want(r):
            return r
    return None


def spanish_match(s):
    W().settings(s, "es-en", direction="production")
    r = match(s, "es-en", WORDS[0], WORDS[:8])
    s.note("rows", r["match"]["rows"])


def arabic_match(s):
    W().settings(s, "ar-en", direction="comprehension")
    s.note("rows", match(s, "ar-en", ARABIC[0], ARABIC)["match"]["rows"])


at("a match", "/words/es-en/study", spanish_match)
at("an Arabic match", "/words/ar-en/study", arabic_match)

DUSTET, LOVE = "دوستت دارم و همیشه با تو هستم.", "دوست داشتن|love"
RUFE = "Ich rufe dich morgen früh wieder an."


def asked(p, key, src, form, direction, make):
    def go(s):
        c = sqlite3.connect(str(s.tree / "corpus" / (p + ".words.db")))
        head, _, trans = key.partition("|")
        refs = {r: {"at": "2026-01-01T00:00:00+00:00", "src": t} for r, t in c.execute("SELECT ref, src FROM sent WHERE key = ?", (head,)) if t != src}
        c.close()
        W().settings(s, p, direction=direction)
        d = s.tree / "words" / p
        d.mkdir(parents=True, exist_ok=True)
        (d / "blocked.json").write_text(json.dumps({"refs": refs}, ensure_ascii=False), encoding="utf-8")
        W().drawn(s, p, key, lambda r: r["form"] == form, lambda _k, n: dict(make(head, n), trans=trans))
    return go


def on_the_bank(head, k):
    return dict(W().mature(head, k), form1={"on": True, "at": "2026-01-10T09:00:00+00:00"})


at("a compound's meaning", "/words/fa-en/study", asked("fa-en", LOVE, DUSTET, 5, "comprehension", lambda h, k: W().mature(h, k)))
at("a compound typed", "/words/de-en/study", asked("de-en", "anrufen", RUFE, 2, "production", lambda h, k: W().learning(h, k)))
at("a compound on the bank", "/words/fa-en/study", asked("fa-en", LOVE, DUSTET, 1, "production", on_the_bank))
