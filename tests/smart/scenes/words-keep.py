# SPDX-License-Identifier: GPL-3.0-or-later
"""THE WORDS DOOR'S FILES (a0.8.11, lib/wordskeep.py) over the tree of scenes/words-own.py: what somebody has is put in a backup
and in an export (the test's notes "backup", "export", and damaged or newer ones), then the door is another person's: empty, or
with a word and a set of their own.  Persian stands for a language written from the right."""
import base64
import io
import json
import shutil
import zipfile

import scene as sc
from scene import scene

FA = ("سگ در خانه است.", "The dog is in the house.")


def ask(s, path, pair, **more):
    r = s.doors.post("/words/api/" + path, sc.LOADED["words"].pair(pair, **more)).json
    assert r.get("ok"), (path, r)
    return r


def fill(s):
    """One person's door: two languages, sentences, a set, two words typed, and answers."""
    import wordstore
    own = sc.LOADED["words-own"]
    own.two(s)
    ask(s, "own-save", "fa-en", src=FA[0], dst=FA[1], words=[{"at": 0, "len": 2, "meaning": "dog", "ties": [[4, 3]]}])
    for pair in ("it-en", "fa-en"):
        p = tuple(pair.split("-"))
        wordstore.add_confirm(*p, "xyzzy" if pair == "it-en" else "ققق", "a made-up word", sentence="From a book of mine: xyzzy.", own=True)
        sid = wordstore.make_set(*p, "Animals")["id"]
        d = s.tree / "words" / pair / "meanings"
        d.mkdir(parents=True, exist_ok=True)
        head, trans, now = ("banca", "bench", "pew") if pair == "it-en" else ("سگ", "dog", "hound")
        (d / wordstore.file_of(head + "|" + trans)).write_text(json.dumps(
            {"key": head, "trans": trans, "head": head, "was": trans, "now": now, "outcome": "changed", "by": "assistant", "why": "Said better."},
            ensure_ascii=False), encoding="utf-8")
        wordstore.put_in_set(*p, sid, "banca" if pair == "it-en" else "سگ", meaning=None if pair == "it-en" else "dog", own=pair != "it-en")


def newer(raw, manifest, fmt):
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw)) as a, zipfile.ZipFile(out, "w") as b:
        for i in a.infolist():
            got = a.read(i)
            b.writestr(i, json.dumps(dict(json.loads(got), format=fmt)) if i.filename == manifest else got)
    return out.getvalue()


def files(s):
    import wordsexport
    d = s.doors
    backup = d.get("/words/api/backup").body
    got = {"backup": backup, "newer": newer(backup, "parseh-words-backup.json", "parseh-words-backup/2"),
           "damaged": sc.LOADED["settings"].damaged(backup, next(n for n in zipfile.ZipFile(io.BytesIO(backup)).namelist() if "/schedule/" in n))}
    for pair, name in (("it-en", "export"), ("fa-en", "export_fa")):
        x = wordsexport.survey(*pair.split("-"))
        made = ask(s, "export-make", pair, **{g: [i["id"] for i in x[g]] for g in wordsexport.GROUPS})
        got[name] = d.get("/words/api/export-file?token=" + made["token"]).body
    for k, v in got.items():
        s.note(k, base64.b64encode(v).decode())


def stand(s, app, empty):
    import wordstore
    sc.LOADED["words-own"].stand(s, app)
    fill(s)
    files(s)
    if empty:
        for d in (s.tree / "words").iterdir():
            shutil.rmtree(d) if d.is_dir() else d.unlink()
        wordstore._SCHED.clear()
    (s.tree / "config" / "backups.json").unlink(missing_ok=True)

    def kept():
        """What the door has: a pair -> words studied, sets, sentences; and how many backups of before."""
        root = s.tree / "words"
        out = {p.name: [sum(1 for f in p.glob("schedule/*.json") if json.loads(f.read_text())["introduced"]), sorted(json.loads(f.read_text())["name"] for f in p.glob("sets/*.json")),
                        len(list(p.glob("sentences/*.json")))] for p in sorted(root.glob("*-*")) if p.is_dir()}
        return {"pairs": out, "before": len(list((root / "saved").glob("*.zip"))) if (root / "saved").is_dir() else 0}
    sc.LOADED["words"].later("what is kept")(kept)

    def mine():
        wordstore.make_set("it", "en", "Only here")
        return True
    sc.LOADED["words"].later("a set made here")(mine)

    def since():
        """A word of the backup answered here after it was made."""
        import datetime
        known = next(d["key"] for d in map(json.loads, (f.read_text() for f in sorted((s.tree / "words/it-en/schedule").glob("*.json")))) if d.get("history"))
        wordstore.answer("it", "en", known, {"form": 2, "result": "right"}, datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=5))
        return True
    sc.LOADED["words"].later("one word answered since")(since)

    def broken():
        """A word's file here that cannot be read."""
        (s.tree / "words/it-en/schedule/rotto.json").write_text('{"history": [1, ', encoding="utf-8")
        return True
    sc.LOADED["words"].later("a file here that cannot be read")(broken)

    def refuses(on):
        """A folder that takes the first file and then refuses: the set cannot go, and the word's file cannot go back."""
        import os
        real = refuses.__dict__.setdefault("real", (os.replace, os.unlink))
        os.replace, os.unlink = real
        if not on:
            import wordsbackup
            wordsbackup.recover()
            return sc.LOADED["words-keep"].answers(s)
        put = []

        def replace(a, b, **k):
            if "/it-en/schedule/" in str(b) and "/.swap-" not in str(b):
                if put:
                    raise PermissionError(13, "Permission denied", str(b))
                put.append(b)
            return real[0](a, b, **k)

        def unlink(p, **k):
            if "/it-en/sets/" in str(p) and "/.swap-" not in str(p):
                raise PermissionError(13, "Permission denied", str(p))
            return real[1](p, **k)
        os.replace, os.unlink = replace, unlink
        return sc.LOADED["words-keep"].answers(s)
    sc.LOADED["words"].later("the folder refuses")(lambda: refuses(True))
    sc.LOADED["words"].later("the next start")(lambda: refuses(False))
    return s


def answers(s):
    """How often each word was answered."""
    return sorted([f.stem, len(json.loads(f.read_text())["history"])] for f in (s.tree / "words/it-en/schedule").glob("*.json"))


def at(name, path, empty=False, app=False, look=""):
    for a in (False, True)[:2 if app else 1]:
        def go(s, a=a):
            stand(s, a, empty)
            s.opens(path)
        scene("words-keep/" + ("app/" if a else "") + name, shelf="words-own")(go)


at("the door", "/words/?all", app=True)
at("another's door", "/words/?all", empty=True, app=True)
at("a pair", "/words/it-en/", app=True)
at("another's pair", "/words/it-en/", empty=True)
at("the export", "/words/it-en/export", app=True)
at("the export, Persian", "/words/fa-en/export", app=True)
at("settings", "/settings/backups/", empty=True)
at("app settings", "/m/settings/backups/", empty=True, app=True)


def learned(_s):
    import wordstore
    wordstore.add_confirm("it", "en", "lampione", "street lamp", own=True)
    wordstore.answer("it", "en", "lampione", {"form": 2, "result": "right"})


@scene("words-keep/app/a paired computer", shelf="words-own")
def paired(s):
    """A word was answered on the other computer, and has not come here."""
    import wordstore
    stand(s, True, False)
    desk = s.partner("Study desk")
    s.sync()
    desk.do(learned)
    wordstore._SCHED.clear()
    s.opens("/words/?all")


@scene("words-keep/let in", shelf="words-own")
def let_in(s):
    stand(s, False, True)
    sc.LOADED["settings"].let_in()
    s.opens("/words/?all")
