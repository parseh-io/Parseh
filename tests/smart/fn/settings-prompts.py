# SPDX-License-Identifier: GPL-3.0-or-later
"""Your prompts and the skills as the server answers them (lib/promptspage.py, lib/skillspage.py): one store for every way in,
another site refused, a skill's file.  What is drawn is page/settings-prompts.mjs."""
import io
import zipfile

from fn import test
from scene import LOADED

A = LOADED["app"]

API = "/settings/api/prompts/"
BRITISH = {"surface": "video-region", "name": "British spellings", "kind": "added", "text": "Prefer British spellings in {{GLOSS_LANGUAGE}}."}


def names():
    import prompts
    return sorted(p["name"] for p in prompts.all_of())


@test("one store, whichever page a prompt was written on")
def _(t):
    d = A.door(t)
    t.eq(d.post(API + "save", BRITISH).json["ok"], True, "one through the toolbox")
    t.eq(d.post("/studio/api/prompts/save", {"surface": "book-region", "name": "for books", "kind": "added", "text": "Say it short."}).json["ok"], True,
         "one through the studio")
    page = d.get("/settings/prompts/").text
    t.eq([n in page for n in ("British spellings", "for books")], [True, True], "the page has both")
    pid = __import__("prompts").all_of()[0]["id"]
    r = d.get(API + "export?id=" + pid)
    t.has(r.headers["content-disposition"], "attachment; filename*=UTF-8''", "one is exported as a file")
    t.has(r.headers["content-disposition"], ".parseh-prompt.json", "named for what it is")
    t.eq(d.get(API + "export?id=pgone0000").status, 404, "one that is gone is not found")


@test("mine stands, till Parseh's own changes again")
def _(t):
    import promptkit
    import prompts
    d = A.door(t)
    pid = prompts.save({"surface": "video-region", "name": "mine", "kind": "replace", "text": "Gloss it."})["id"]
    was = promptkit.TEMPLATES["video-region"]
    new = t.tmp / "edited.txt"
    new.write_text(open(was, encoding="utf-8").read() + "\nOne line more.\n", encoding="utf-8")
    stale = lambda: [p["stale"] for p in d.post(API + "state", {}).json["prompts"]]                                    # noqa: E731
    t.eq(stale(), [False], "nothing is said while Parseh's own is what it was")
    promptkit.TEMPLATES["video-region"] = str(new)
    t.eq(stale(), [True], "then it has changed")
    t.eq((d.post(API + "uptodate", {"id": pid}).json["ok"], stale()), (True, [False]), "mine stands ends it")
    promptkit.TEMPLATES["video-region"] = was
    t.eq(stale(), [True], "till it changes again, be it back to what it was")


@test("another site writes and deletes nothing")
def _(t):
    d = A.door(t)
    d.post(API + "save", BRITISH)
    pid = __import__("prompts").all_of()[0]["id"]
    for what, body in (("save", {"surface": "ask", "name": "planted", "text": "hello"}), ("delete", {"id": pid})):
        r = d.post(API + what, body, headers={"Sec-Fetch-Site": "cross-site", "Content-Type": "text/plain"})
        t.eq((r.status, "it came from another site" in r.json["error"]), (403, True), "%s from another site is refused, in words" % what)
    t.eq(names(), ["British spellings"], "and the prompts are as they were")


@test("a skill's file")
def _(t):
    d = A.door(t)
    size = {s["name"]: s["zip"] for s in d.get("/settings/api/skills/state").json["skills"]}
    for name in sorted(size):
        a, b = (d.get("/settings/api/skills/download?name=" + name) for _i in range(2))
        t.eq((len(a.body), a.body == b.body, "%s.zip" % name in a.headers["content-disposition"]), (size[name], True, True),
             "%s: a zip of the size the page says, the same bytes each time" % name)
        inside = zipfile.ZipFile(io.BytesIO(a.body)).namelist()
        t.eq(({n.split("/")[0] for n in inside}, name + "/SKILL.md" in inside), ({name}, True), "%s: one folder named like it, SKILL.md inside" % name)
    t.eq(d.get("/settings/api/skills/download?name=nope").status, 404, "a skill there is not is not found")
    t.eq([d.post("/settings/api/skills/" + w, {}).status for w in ("state", "download?name=parseh-gloss")], [405, 405], "and nothing is written there")
