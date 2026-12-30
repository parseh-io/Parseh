# SPDX-License-Identifier: GPL-3.0-or-later
"""HOW THE WORDS PAGES LOOK (a0.8.5's review of them), over the tree of scenes/words-list.py: two sets, one of a long name, with three
studied words; a word answered once and one five times; a word forgotten; `n` other devices that are there."""
import json

import scene as sc
from scene import scene

NAMES = ("Pixel 8", "the kitchen tablet", "the office laptop")
SETS = ("In the kitchen", "Colours and shapes for the weekend trip to the sea")


def stand(s, app=False, n=0):
    import syncexchange
    import wordlist
    import wordstore
    W = sc.LOADED["words"]
    sc.LOADED["words-list"].stand(s, app)
    s.others = n
    wordlist._partners = lambda: [{"id": "0123456789abcde%d" % k, "name": x} for k, x in enumerate(NAMES[:s.others])]
    syncexchange.quiet_ok = lambda _uids: {"ok": True}
    syncexchange.sync_reachable = lambda _uids, why="": None
    for k in range(4):
        sc.LOADED["words"].later("%d other devices" % k)(lambda k=k: setattr(s, "others", k))
    d = s.tree / "words" / "it-en" / "schedule"
    studied = [(f, j) for f, j in ((f, json.loads(f.read_text(encoding="utf-8"))) for f in sorted(d.glob("parola*.json"))) if j.get("history")]
    ids = [wordstore.make_set("it", "en", x)["id"] for x in SETS]
    for _f, j in studied[:3]:
        for i in ids:
            wordstore.put_in_set("it", "en", i, j["head"])
    for (f, j), k in ((studied[3], 1), (studied[4], 5)):
        j["history"] = (j["history"][:1] * k)
        f.write_text(json.dumps(j, ensure_ascii=False), encoding="utf-8")
    s.doors.post("/words/api/forget", W.pair("it-en", key="parola030", where="everywhere"))
    s.note("sets", ids)
    s.note("word", studied[0][1]["head"])
    s.note("one", studied[3][1]["head"])
    s.note("five", studied[4][1]["head"])


def wrong(s):
    """A sentence with a hole and its words below, cane asked."""
    W = sc.LOADED["words"]
    W.settings(s, "it-en", direction="production", typed=False)
    sc.LOADED["words-after"].draw(s, "it-en", "cane", lambda r: r["form"] == 1, "kept", direction="production", typed=False)


def elsewhere(s):
    i = s.doors.post("/words/api/set-make", sc.LOADED["words"].pair("it-en", name="Gone already")).json["id"]
    s.note("gone", i)
    sc.LOADED["words"].later("another device deletes it")(lambda: s.doors.post("/words/api/set-delete", sc.LOADED["words"].pair("it-en", id=i, where="everywhere")).json)


for app in (False, True):
    for name, path, set_up in (("door", "/words/?all", None), ("pair", "/words/it-en/", None), ("list", "/words/it-en/list", None),
                               ("study", "/words/it-en/study", wrong), ("deleted elsewhere", "/words/it-en/", elsewhere)):
        def go(s, app=app, path=path, set_up=set_up):
            stand(s, app)
            if set_up:
                set_up(s)
            s.opens(path)
        scene("words-look/" + ("app/" if app else "") + name, shelf="words-list")(go)
