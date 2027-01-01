# SPDX-License-Identifier: GPL-3.0-or-later
"""WHO MAY CHANGE WHAT (lib/settingspage.py): a setting is the computer's alone when it changes who may reach Parseh, what
Parseh exposes or what Parseh will run; every other is open to each device let in.  Asked of the server itself."""
import ast
import json
import os
import re
from unittest import mock

import fn
from fn import test
from scene import LOADED

A = LOADED["app"]

ALONE = {"network.doors", "network.extra", "network.port", "network.code", "network.forget", "network.cert", "parseh.update"}
OPEN = {"reading.get", "reading.remove", "reading.stop", "latex.theme", "latex.rename", "latex.import", "latex.packages", "latex.limit", "latex.forget",
        "speech.get", "speech.remove", "speech.stop", "prompts.save", "prompts.delete", "arasaac.get", "arasaac.remove", "arasaac.stop"}


def let_in():
    """Whoever asks is another device, let in over the Wi-Fi."""
    import network
    return mock.patch.multiple(network, where=lambda ip, doc=None: network.LAN, may_connect=lambda ip, doc=None: True, let_in=lambda *a, **k: True)


def answered():
    """Every address serve.py answers under /settings/api/ and /lookup/api/, read from what it is written with."""
    tree, out = ast.parse((fn.ROOT / "serve.py").read_text(encoding="utf-8")), set()

    def words(node):
        return [c.value for c in ast.walk(node) if isinstance(c, ast.Constant) and isinstance(c.value, str)]
    out.update(w for w in words(tree) if w.startswith("/settings/api/") and len(w) > 14 and not w.endswith("/"))
    for f in ast.walk(tree):
        if not isinstance(f, ast.FunctionDef):
            continue
        for c in ast.walk(f):
            if f.name in ("_lookup_api", "_likelihood_api") and isinstance(c, ast.Compare) and isinstance(c.left, ast.Name) and c.left.id == "what":
                out.update({"_lookup_api": "/lookup/api/", "_likelihood_api": "/settings/api/lm-likelihood/"}[f.name] + w for x in c.comparators for w in words(x))
            if f.name == "_reading_key" and isinstance(c, ast.Tuple) and len(c.elts) == 3 and len(words(c)) >= 2:        # (a kind with nothing to delete says None)
                out.update("/lookup/api/" + w for w in words(c)[1:])
    return out


@test("every address that changes something is in the table, and nothing else is")
def _(t):
    A.door(t)
    import network
    import settingspage as S
    found = answered()
    t.ok(len(found) > 60, "the addresses were found", len(found))
    t.eq([sorted(found - set(S.ROUTES)), sorted(set(S.ROUTES) - found)], [[], []], "each answered address says who may use it, and each that says so is answered")
    t.eq([r for r, w in S.ROUTES.items() if w not in (S.READ, S.KNOCK) for k in w if k not in S.SETTINGS], [], "each names settings there are")
    ok, why = S.may_post("/lookup/api/getsomethingnew", network.SELF)
    t.eq([ok, "not in the table" in why, S.may("network.nothing", network.SELF)], [False, True, False], "one nobody wrote down is refused, even to the computer")


@test("who may do what")
def _(t):
    A.door(t)
    import network
    import settingspage as S
    t.eq([sorted(k for k in ALONE if S.may(k, network.LAN)), sorted(k for k in OPEN if not S.may(k, network.LAN))], [[], []], "what reaches, exposes or runs is the computer's; downloads, themes, prompts and pictograms are any device's")
    for k in S.SETTINGS:
        t.eq([S.may(k, w) for w in (network.SELF, network.LAN, network.VPN)], [True] + [S.SETTINGS[k][0] is None] * 2, "%s: the computer may, and a device let in unless it is the computer's alone" % k)
    t.eq([S.SETTINGS[k][0] for k in ("network.port", "network.cert", "parseh.update")], [S.REACH, S.EXPOSE, S.RUN], "and each says which of the three it is")
    said = S.refusal("network.port")
    for part in ("changed on the computer Parseh runs on", S.REACH, S.SETTINGS["network.port"][1]):
        t.has(said, part, "the refusal says so")


@test("the doors of Settings")
def _(t):
    d = A.door(t)
    import settingspage as S
    listed = [k for door in S.DOORS for k in door[3]]
    t.eq([len({door[0] for door in S.DOORS}), len(listed)], [len(S.DOORS), len(set(listed))], "each has its address, and no setting is on two")
    t.eq(sorted(set(S.SETTINGS) ^ set(listed)), sorted(S.ELSEWHERE), "every setting is on one, but those whose button is on another page")
    first = d.get("/settings/").text
    for href, name, _what, keys in S.DOORS:
        card = re.search(r'<a class="door"[^>]*href="%s">.*?</a>' % re.escape(href), first, re.S)
        if not t.ok(card, "%s is on the first page of Settings" % name):
            continue
        t.has(card.group(0).replace("&amp;", "&"), name.split(" ·")[0].split(" (")[0].split(" ")[0], "%s: by its name" % name)
        if keys:
            t.has(card.group(0), "any device let in" if S.open_to_all(keys) else "changed on the computer only", "%s: and it says who may" % name)
        row = d.get(href)
        t.eq([row.status, 'class="sdoor on" href="%s" aria-current="page"' % href in row.text.replace('data-layout="browser" ', ""), len(re.findall(r'class="sdoor[" ]', row.text))], [200, True, len(S.DOORS)], "%s: every door is on its page, this one marked" % name)
    import version
    t.has(first, version.VERSION, "the version is said")


@test("a device let in, at the server")
def _(t):
    d = A.door(t)
    import settingspage as S
    with let_in():
        for path, body, key in (("/settings/api/network", {"lan": True}, "network.doors"), ("/settings/api/code", {}, "network.code"), ("/settings/api/forget", {"all": True}, "network.forget"), ("/settings/api/update/apply", {}, "parseh.update")):
            r = d.post(path, body)
            t.eq([r.status, r.json["error"]], [403, S.refusal(key)], "%s: refused in the setting's own words" % path)
        t.eq(d.post("/lookup/api/getsomethingnew", {}).status, 404, "an address nobody wrote down")
    t.eq([d.post("/settings/api/code", {}).json["ok"]], [True], "the computer may")


@test("the pairing code is shown on the computer only")
def _(t):
    d = A.door(t)
    import network
    import settingspage as S
    live = network.say_code(network.code()["code"])
    page = d.get("/settings/network/").text
    t.eq([live in page, "data-fresh-code" in page], [True, True], "the computer sees it, and may have a new one")
    with let_in():
        page = d.get("/settings/network/").text
    t.eq([live in page, '<div class="code" data-code>' in page, "data-fresh-code>" in page, "data-save>" in page], [False] * 4, "a device let in is shown neither the code nor a button that would do nothing")
    for said in ("The code is shown on the computer only.", S.SETTINGS["network.port"][1].replace("'", "&#x27;")):
        t.has(page, said, "and is told why")


@test("speech to text and pictograms, on a device let in")
def _(t):
    d = A.door(t)
    import network
    with let_in():
        page = d.get("/settings/speech/").text
        state = json.loads(page.split('<script id="sp-state" type="application/json">', 1)[1].split("</script>", 1)[0])
    t.eq([state["where"], set(state["may"].values()), "data-lock=" in page, "any device let in" in page], [network.LAN, {True}, False, True], "nothing on the speech door is shut to it, and it says so")


@test("an address of an older Parseh still leads there")
def _(t):
    d = A.door(t)
    for path, to in (("/lookup/", "/settings/reading-help/"), ("/lookup", "/settings/reading-help/"), ("/lookup/index.html", "/settings/reading-help/"), ("/lookup/?from=old", "/settings/reading-help/?from=old"),
                     ("/settings/reading-help", "/settings/reading-help/"), ("/settings/speech", "/settings/speech/")):
        r = d.get(path)
        t.eq([r.status, r.headers["location"].endswith(to), "#" in r.headers["location"]], [302, True, False], "%s: and the browser keeps the place on the page it was asked for" % path)
    t.eq([d.post(p, {}).status for p in ("/lookup/", "/settings/speech/")], [405, 405], "a page is not posted to")
    page = d.get("/settings/reading-help/").text
    t.ok('<a href="/settings/speech/">speech to text</a>' in page and 'data-get="speech' not in page, "Reading help names the speech door and does not repeat it")


@test("LM likelihood: a device chooses among what is there, and learns no path")
def _(t):
    d = A.door(t)
    import lmlikelihoodconfig as L
    model = {"path": str(t.tmp / "a-model"), "model_id": "installed-model", "source": "unsloth", "name": "Installed", "size": 5, "id": "m1", "identity": {"path": str(t.tmp / "a-model"), "size": 5}, "architecture": "llama"}
    with mock.patch.multiple(L, runtime_status=lambda *a, **k: {"available": False, "say": "Not installed."}, discover=lambda *a, **k: ([dict(model)], [])):
        t.eq(d.post("/settings/api/lm-likelihood/save", {"source": "unsloth"}).status, 200, "the computer says where to look")
        with let_in():
            t.eq([d.post("/settings/api/lm-likelihood/save", {"path": model["path"]}).status, d.post("/settings/api/lm-likelihood/install", {}).status], [403, 403], "a device neither names a file nor installs")
            got = d.post("/settings/api/lm-likelihood/models", {})
            t.eq([got.status, "path" in got.json["models"][0]], [200, False], "it is shown the models, without their paths")
            page = d.get("/settings/lm-likelihood/").text
            t.eq(["<fieldset disabled>" in page, str(t.tmp) in page + got.text, 'id="lm_models"' in page], [True, False, True], "and the page's own settings are shut")
    for key in ("path", "python", "model", "base_url", "gpu_layers"):
        r = d.post("/youtube/api/transcribe/review-likelihood", {"job": "ABCDEFGHIJKLMNOP", "source_sha256": "source", "revision": "rev", key: "override"})
        t.eq([r.status, r.json["code"]], [400, "bad-review"], "nor does a review name its own %s" % key)


# ------------------------------------------------------------------------------- a book made in place by an agent
def being_made():
    import books
    import making
    made = making.make({"lang": "it", "gloss": "en", "title": "Il gatto", "title_latin": "Il gatto"}, {"name": "a.txt", "data": b"Il gatto dorme.\n"}, into=books.BOOKS_DIR)
    return made["path"], "/books/italian/" + os.path.basename(made["path"])


@test("a book an agent makes: a device does all but open the folder")
def _(t):
    d = A.door(t)
    A.here(t.tmp)
    import making
    import serve
    path, book = being_made()
    opened = []
    with mock.patch.multiple(making, _library_again=lambda: None, open_folder=opened.append), mock.patch.object(serve.Handler, "_write_library", lambda s: {"ok": True, "error": ""}):
        with let_in():
            r = d.post("/books/__making/instructions", {"book": {"lang": "fa", "gloss": "en"}}).json
            t.eq([r["ok"], r["skill"]["available"], r["skill"]["text"].startswith("Parseh request · parseh-book · ")], [True, True, True], "the instructions and the request for the skill")
            r = d.ask("POST", "/books/__make?name=cane.txt&book=" + '%7B%22lang%22%3A%22it%22%2C%22gloss%22%3A%22en%22%2C%22title%22%3A%22Il%20cane%22%7D', b"Il cane corre.\n").json
            t.eq([r["ok"], r["here"], r["open_said"], os.path.isfile(os.path.join(os.path.dirname(path), "il-cane", "original", "cane.txt"))], [True, False, making.OPEN_SAID, True], "a folder is made")
            r = d.get(book + "/__making").json
            t.eq([r["making"], r["here"], r["path"], r["name"], d.get(book + "/reader/__making").json["making"]], [True, False, path, "Il gatto", True], "the panel, from the book and from its reader")
            t.eq(d.post(book + "/__making/ask", {"line": "shorter glosses"}).json["count"], 1, "a thing asked of the agent")
            r = d.post(book + "/__making/instructions", {}).json
            t.eq([r["written"][:2], r["said"]], [["AGENTS.md", "CLAUDE.md"], making.INSTRUCTIONS_AGAIN_SAID], "what the agent reads, written again")
            r = d.post(book + "/__making/part", {"text": "Il gatto torna.", "chapter": "new", "label": "p2"}).json["part"]
            t.eq([r["n"], r["chapter"]], [2, "new"], "a part pasted")
            r = d.ask("POST", book + "/__making/part?name=due.txt&chapter=last&join=paragraph&label=x", b"E poi dorme.\n").json["part"]
            t.eq([r["file"], r["join"]], ["original/part-003-due.txt", "paragraph"], "and one sent as a file")
            t.eq([d.post(book + "/__making/more", {}).status, d.post(book + "/__making/more", {"more_coming": False}).json], [400, {"ok": True, "more_coming": False}], "this is all the text: only when it is said")
            r = d.get(book + "/__making").json
            t.eq([[(p["n"], p["state"]) for p in r["parts"]], r["more_coming"]], [[(1, "added"), (2, "added"), (3, "added")], False], "and the panel has it")
            r = d.post(book + "/__making/open", {})
            t.eq([r.status, r.json["error"], r.json["path"], opened], [403, making.OPEN_SAID, path, []], "opening the folder is the computer's: refused, with the path to copy")
            r = d.post(book + "/__making/finish", {})
            t.ok([r.status, r.json["confirm"]] == [409, True] and any("part 1 has not been taken" in b for b in r.json["blockers"]), "Finish says first what it waits for", r.json)
            t.eq(d.get(book + "/__making").json["finish"]["state"], "idle", "and starts nothing")
            t.eq(d.post(book + "/__making/finish", {"confirm": True}).json["started"], True, "pressed again it starts")
            t.clock.move(5)
        with open(os.path.join(path, "ASKS.md"), encoding="utf-8") as f:
            t.has(f.read(), "shorter glosses", "what was asked is in the file the agent reads")
        t.eq([d.post(book + "/__making/open", {}).json["ok"], opened], [True, [path]], "the computer opens it")
        making._end_making(path)
        with let_in():
            r = d.post(book + "/__making/part", {"text": "x"})
            t.eq([r.status, "reopen the making" in r.json["error"]], [409, True], "a finished book takes no part")
            t.eq([d.post(book + "/__making/reopen", {}).json["state"], d.post(book + "/__making/reopen", {}).status], ["making", 409], "until it is reopened, once")


@test("a book an agent makes is written by nobody else till it is finished")
def _(t):
    d = A.door(t)
    A.here(t.tmp)
    import making
    path, book = being_made()
    shut = [book + "/reader/" + x for x in ("__edit/chunk", "__edit/meta", "__divide/chunk", "__struct/section", "__struct/chapter", "__region/apply", "__reading/free")]
    for p in shut:
        r = d.post(p, {})
        t.eq([r.status, r.json["making"], r.json["error"]], [409, True, making.LOCK_SAID], "%s: refused, and why" % p.rsplit("/reader/")[-1])
    with open(os.path.join(path, "main.tex"), "rb") as f:
        was = f.read()
    r = d.post(book + "/__append", {"text": "Il cane corre.", "chapter": "last"}).json
    t.eq([r["ok"], r["making"], r["part"]["n"], r["part"]["chapter"], d.post(book + "/__append", {"text": "Ancora."}).json["part"]["chapter"]], [True, True, 2, "last", "new"], "text added by hand becomes a part for the agent")
    with open(os.path.join(path, "main.tex"), "rb") as f:
        t.eq(f.read() == was, True, "and the book itself is not touched")
    t.ok(d.post(book + "/reader/__reading/fold", {}).status != 409, "what the agent does not write is not shut")
    making._end_making(path)
    t.eq([p for p in shut if d.post(p, {}).status == 409], [], "finished, they answer as for any book")
    t.eq([d.post(book + "/__append", {"text": "more"}).json["error"], d.get(book + "/__making").json["making"]], ["this book has no chapters to add to (no chN.tex)", False], "and so does the door that adds text")
    with let_in():
        phone = d.get("/books/add/").text
    t.eq([phone == d.get("/books/add/").text, "computer only" in phone.lower()], [True, False], "the page that adds a book is the same for every device")
