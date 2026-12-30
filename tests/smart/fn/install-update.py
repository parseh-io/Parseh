# SPDX-License-Identifier: GPL-3.0-or-later
"""PARSEH UPDATED IN PLACE (lib/updater.py, /settings/update/): small releases made as lib/release.py makes them, installed in a folder beside
a person's things.  What an update may touch, the zip held to its own list, the plan, the update applied, stopped half way, undone, and what
the page says.  The helper runs here, in the test's own process; what it starts (the guide, the readers) is answered by the test."""
import ast
import hashlib
import html
import io
import json
import os
import shutil
import sys
import urllib.error
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import door
import web
from fn import ROOT, test

FORMATS = {"parseh-schedule": 1, "parseh-prefs": 1}
A087 = {**FORMATS, "parseh-words": 1, "parseh-texts": 1, "parseh-sentences": 1, "parseh-glosspace": 1}
ENV = {"conda": {"python": "python=3.12", "deno": "deno"}, "pip": {"numpy": "numpy>=1.24"}}
OLD, NEW, NEXT = "a0.3.2", "a0.3.3", "a0.3.4"
A = {"VERSION": b"a0.3.2\n", "serve.sh": b"#!/bin/sh\necho serving\n", "build.sh": b"#!/bin/sh\nexit 0\n", "lib/a.py": b"A = 1\n", "lib/retired.py": b"RETIRED = True\n", "lib/parseh.css": b"body { color: black }\n",
     "lib/deep/only.py": b"ONLY = 1\n", "html-guide/site/index.html": b"<p>the guide</p>\n", "books/.gitkeep": b"", "config/.gitkeep": b"", "clips/README.md": b"# clips\n"}
B = {**{k: v for k, v in A.items() if k not in ("lib/retired.py", "lib/deep/only.py")}, "VERSION": b"a0.3.3\n", "lib/a.py": b"A = 2\n", "lib/new.py": b"NEW = 1\n", "docs/new.md": b"# new in B\n"}
SMALL = {"exercises/english/d/schedule/0123456789ab.json": b'{"history": [{"grade": 4}]}', "config/prefs.json": b'{"settings": {"parseh_theme": {"v": "dark"}}}', "config/network.json": b'{"port": 7961}',
         "books/english/x/book.json": b'{"slug": "x"}',
         **{"words/fa-en/" + k: b'{"x": "%d"}' % i for i, k in enumerate(("pair.json", "schedule/%D8%A8%D9%84.json", "sets/c5497066.json", "sentences/s1.json", "undo/20261216T015104-62ce23de.json", "blocked.json", "here.json"))}}
LARGE = {"books/english/x/narration.mp3": b"ID3" + b"\1" * 5000, "dict/xx.db": b"SQLite format 3\0" + b"\2" * 3000, "mt/fa-en/model.bin": b"\3" * 4000, "stt/models/large-v3-turbo/model.bin": b"\4" * 4000,
         "stt/runtime/1-cp312/ctranslate2/_ext.so": b"\x7fELF" + b"\5" * 3000, "stt/tmp/job.pcm": b"\6" * 500, "arasaac/pictograms/6964.png": b"\x89PNG\r\n\x1a\n" + b"\7" * 3000, "arasaac/manifest.json": b'{"format": 1}',
         ".tls/key.pem": b"-----BEGIN PRIVATE KEY-----\nxyz\n"}
MINE = {**SMALL, **LARGE}
YOURS = b"# my own notes\n\x00\xff and a few bytes no text editor would write\n"


def write(root, files):
    for rel, data in files.items():
        p = Path(root, rel)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        os.chmod(p, 0o755 if rel.endswith(".sh") else 0o644)


def make(files, version, formats=None, env=None):
    import release
    listed = [(rel, data, 0o755 if rel.endswith(".sh") else 0o644) for rel, data in sorted(files.items())]
    commit = hashlib.sha1(version.encode()).hexdigest()
    m = release.manifest_of(listed, version, commit, 1790000000, {"data_formats": formats or FORMATS, "environment": env or ENV})
    return release.zip_bytes(listed, m, "parseh-%s/" % version, 1790000000, commit), m


class Parseh:
    """One installed in a folder: `files` of `version`, a person's things beside them."""
    def __init__(self, t, files=A, version=OLD, mine=MINE, at="parseh", **kw):
        import updater
        self.u, self.root, self.t, self.asked = updater, str(t.tmp / at), t, []
        write(self.root, files)
        write(self.root, mine)
        self.m = make(files, version, **kw)[1]
        import release
        Path(self.root, updater.MANIFEST).write_bytes(release.manifest_bytes(self.m))

    at = lambda self, *rel: Path(self.root, *rel)

    def chosen(self, files=B, version=NEW, data=None, **kw):
        """The zip given to Settings; the plan."""
        p = self.t.tmp / "sent.zip"
        p.write_bytes(make(files, version, **kw)[0] if data is None else data)
        self.u.take(self.root, str(p), "zip", "parseh-%s.zip" % version)
        return self.u.plan(self.root)

    def helper(self, *what, dies=None):
        """The helper: how it ended.  `dies`: after how many files the computer goes off."""
        class Off(BaseException):
            pass
        put, left = self.u.Apply._put, [dies]

        def _put(a, *args):
            if left[0] == 0:
                raise Off
            left[0] = left[0] and left[0] - 1
            return put(a, *args)
        ran = lambda _a, cmd: (self.asked.append([Path(x).name for x in cmd]), (True, "done"))[1]
        here = os.getcwd()
        with mock.patch.object(self.u.Apply, "_put", _put), mock.patch.object(self.u.Apply, "_run", ran), mock.patch.object(self.u.Apply, "post_later", lambda a: self.asked.append("later")), redirect_stdout(io.StringIO()):
            try:
                return self.u.main([*(what or ["run"]), self.root])
            except Off:
                return "off"
            finally:
                os.chdir(here)

    def update(self, files=B, version=NEW, insist=False, **kw):
        self.chosen(files, version, **kw)
        self.job = self.u.begin(self.root, insist=insist)
        self.t.clock.move(1)
        return self.helper(), self.report

    report = property(lambda self: self.u.state(self.root).get("report") or {})
    copy = lambda self, *rel: self.at(self.u.WORK, "jobs", self.job["id"], *rel)
    not_as = lambda self, files: [r for r, x in files.items() if not self.at(r).is_file() or self.at(r).read_bytes() != x or bool(self.at(r).stat().st_mode & 0o111) != r.endswith(".sh")]

    def page(self):
        import network
        import updatepage
        return updatepage.page(self.u.plan(self.root), self.u.settings(self.root), self.u.state(self.root), network.SELF, copies=self.u.content_copies(self.root))


def refused(what, *a, **k):
    import updater
    try:
        what(*a, **k)
    except updater.Refused as e:
        return e
    return None


@test("what an update may never touch")
def _(t):
    import updater
    no = ("../evil", "/etc/passwd", "a\\b", "c:/x", "a//b", "lib/./x", ".runtime/env/bin/python3", ".cache/reader-meta/a.json", ".git/config", ".parseh-update/helper.py", "youtube/videos/en/v/video.json", updater.MANIFEST, "serve.log", ".serve.pid", "", "words/x", *MINE)
    t.eq([x for x in no if not updater.guard(x)], [], "nothing outside its folder, nothing of a person's, nothing of this computer's")
    t.eq([x for x in (*A, *B, "exercises/README.md", "serve.bat") if updater.guard(x)], [], "its own files, and the notes in the empty folders")


@test("newer, older, and what is installed with it")
def _(t):
    import updatepage
    import updater as U
    t.eq([U.direction_of(*x) for x in ((OLD, "a0.3.10"), ("a0.3.10", "a0.3.9"), (OLD, OLD), ("a0.9", "b0.1"))], ["newer", "older", "same", "newer"], "which way it goes")
    t.eq([updatepage.go_label(*x) for x in (("newer", NEW), ("older", "a0.3.1"), ("same", OLD))], ["Update to a0.3.3", "Go back to a0.3.1", "Install a0.3.2 again"], "and the button says so")
    got = U.environment_plan(ENV, ENV, "newer", NEW)
    t.eq((got["install"], got["kept"], got["blocked"], "Nothing to install" in got["said"]), ([], [], "", True), "nothing else to install")
    more = {**ENV, "pip": {"numpy": "numpy>=1.26", "six": "six>=1.16"}}
    t.eq(sorted(i["line"] for i in U.environment_plan(ENV, more, "newer", NEW)["install"]), ["numpy>=1.26", "six>=1.16"], "what the newer needs")
    down = U.environment_plan(more, {**ENV, "pip": {"numpy": "numpy>=1.24", "zstd": "zstandard"}}, "older", "a0.3.1")
    t.eq(([i["line"] for i in down["install"]], [(k["line"], k["wanted"]) for k in down["kept"]], "stays as the newer version made it" in down["said"]), (["zstandard"], [("numpy>=1.26", "numpy>=1.24")], True), "going back, what is newer stays")
    py = {**ENV, "conda": {"python": "python=3.13"}}
    t.eq(("different Python" in U.environment_plan(ENV, py, "newer", "a0.4.0")["blocked"], U.environment_plan(py, ENV, "older", OLD)["blocked"]), (True, ""), "another Python cannot be put in; an older one is not asked for")


@test("what a version reads of what another wrote")
def _(t):
    import updater as U
    here = lambda n, *files: (write(t.tmp / n, {f: b"{}" for f in files}), str(t.tmp / n))[1]
    plan = lambda old, new, *r: U.formats_plan({"data_formats": old}, {"data_formats": new}, OLD, *r)
    names = lambda rows: [(r["name"], r["from"], r["to"]) for r in rows]
    two = {**FORMATS, "parseh-schedule": 2}
    up, down = plan(FORMATS, two), plan(two, FORMATS)
    t.eq((names(up["raised"]), up["lowered"]), ([("parseh-schedule", 1, 2)], []), "a newer way of writing answers")
    t.eq((names(down["lowered"]), "answers so far" in down["said"]), ([("parseh-schedule", 2, 1)], True), "going back to the older is told in words")
    words, texts = here("w", "words/fa-en/pair.json"), here("x", "words/fa-en/pair.json", "texts/persian/0123456789ab.json")
    got = plan(A087, FORMATS, words)
    t.eq((got["lowered"], got["said"]), ([], ""), "the words were written that way before they were numbered")
    got = plan(A087, FORMATS, texts)
    t.eq((names(got["lowered"]), "Texts shelf" in got["said"], "words you study" in got["said"]), ([("parseh-texts", 1, None)], True, False), "texts were not: they are named, and only they")
    t.eq([r["name"] for r in plan(A087, FORMATS)["lowered"]], ["parseh-glosspace", "parseh-sentences", "parseh-texts"], "with no install to look in, all it does not know")
    got = plan(FORMATS, {**FORMATS, "parseh-words": 1}, words)
    t.eq((got["raised"], got["lowered"], got["said"]), ([], [], ""), "their number written down for the first time changes nothing")
    w2 = {**FORMATS, "parseh-words": 2}
    t.eq([names(plan(x, w2, words)["raised"]) for x in (FORMATS, {**FORMATS, "parseh-words": 1})], [[("parseh-words", 1, 2)]] * 2, "a second way of writing them does")
    got = plan(w2, FORMATS, words)
    t.eq((names(got["lowered"]), "words you study" in got["said"]), ([("parseh-words", 2, 1)], True), "and going back from it")


@test("what goes wrong is said in words")
def _(t):
    import updater as U
    words, line = U.plainly(FileNotFoundError(2, "No such file or directory", "/p/x.part"), "keeping a copy of Parseh's files as they are")
    t.eq((words, line[:46]), ("It stopped while keeping a copy of Parseh's files as they are: a file it needed was not there.", "FileNotFoundError: [Errno 2] No such file or d"), "a file not there, with Python's line apart")
    for what, e, said in (("a full disk", OSError(28, "No space left on device"), "The disk is full."), ("a file it may not change", PermissionError(13, "Permission denied"), "This computer did not let it change a file.")):
        t.eq(U.plainly(e)[0], said, what)
    words, line = U.plainly(KeyError("files"), "writing down what is installed")
    t.eq(("did not expect" in words, line), (True, "KeyError: 'files'"), "what nobody thought of")
    t.eq([U.plainly(U.Refused("Parseh did not stop.")), U.plainly(U.Refused("x.", detail="OSError: y"))], [("Parseh did not stop.", ""), ("x.", "OSError: y")], "a refusal is in words already")


@test("what can be updated, and by which zip")
def _(t):
    p = Parseh(t)
    got = p.u.installed(p.root)
    t.eq((got["refused"], got["version"]), (None, OLD), "one unpacked from a release")
    (t.tmp / "bare").mkdir()
    (t.tmp / "bare/VERSION").write_text("a0.3.2\n")
    got = p.u.installed(str(t.tmp / "bare"))
    t.eq((got["manifest"], [x in got["refused"] for x in ("no list of its own files", "Install this version fresh from a release", "python3 ", "./", "git clone", "unzip ")]), (None, [True] * 2 + [False] * 4), "one with no list of its files is not, and is told what to do with no command to type")
    p.at(".git").mkdir()
    got = p.u.installed(p.root)
    t.eq((got["git"], "git checkout" in got["refused"], "releases" in got["refused"]), (True, True, True), "nor is a git checkout")
    p.at(".git").rmdir()
    good = make(B, NEW)[0]
    box = io.BytesIO()
    with zipfile.ZipFile(box, "w") as z:
        z.writestr("parseh-a0.3.3/VERSION", "a0.3.3\n")
    other = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(good)) as a, zipfile.ZipFile(other, "w") as z:
        for i in a.infolist():
            z.writestr(i, b"A = 9\n" if i.filename.endswith("lib/a.py") else a.read(i))
    for what, data, why in (("no zip at all", b"not a zip", "not a zip"), ("a zip of something else", box.getvalue(), "not a release"), ("one changed since", other.getvalue(), "damaged, or was changed"),
                            *(("one that would write on " + x, make({**B, x: b"{}"}, NEW)[0], x) for x in ("config/network.json", "stt/models/large-v3/model.bin", "words/fa-en/pair.json"))):
        e = refused(p.chosen, data=data)
        t.eq((why in str(e), p.u.candidate(p.root), (t.tmp / "sent.zip").exists()), (True, None, False), "refused, and not kept: " + what)
    p.chosen()
    c = p.u.candidate(p.root)
    t.eq((c["version"], c["source"], c["name"], p.u.candidate_manifest(p.root)["files"] == make(B, NEW)[1]["files"]), (NEW, "zip", "parseh-a0.3.3.zip", True), "a good one waits")
    p.u.discard(p.root)
    t.eq(p.u.candidate(p.root), None, "until it is put away")


@test("the plan, before anything is done")
def _(t):
    p = Parseh(t)
    write(p.root, {"lib/parseh.css": b"/* mine */\n", "html-guide/site/index.html": b"<p>compiled here</p>\n", "docs/new.md": b"my own notes\n"})
    os.chmod(p.at("serve.sh"), 0o644)
    os.chmod(p.at("lib/a.py"), 0o664)
    got = p.chosen()
    t.eq({k: sorted(v) if isinstance(v, list) else v for k, v in got.items() if k in ("refused", "direction", "target", "delete", "edited", "compiled", "foreign", "added", "modes", "needs_insist")},
         {"refused": None, "direction": "newer", "target": NEW, "delete": ["lib/deep/only.py", "lib/retired.py"], "edited": ["lib/parseh.css"], "compiled": ["html-guide/site/index.html"], "foreign": ["docs/new.md"], "added": 1, "modes": 1, "needs_insist": False},
         "file by file: gone, changed by hand, compiled here, somebody else's, new, no longer run")
    acts = p.u.diff(p.root, p.m, p.u.candidate_manifest(p.root))
    t.eq({r for r, _k in acts["write"] + acts["delete"]} & set(MINE), set(), "nothing of the person's is in it")
    p.u.discard(p.root)
    write(p.root, A)
    p.at("docs/new.md").unlink()
    got = p.chosen(A, OLD)
    t.eq((got["direction"], got["refused"], got["same_build"], "already is" in got["said"]), ("same", None, True, True), "the same again")
    q = Parseh(t, B, NEW, at="q", formats={**FORMATS, "parseh-schedule": 2})
    got = q.chosen(A, OLD)
    t.eq((got["direction"], "OLDER" in got["said"], "goes back" in got["said"], got["needs_insist"]), ("older", True, True, True), "going back is said, and that something of theirs will not be read")
    e = refused(q.u.begin, q.root)
    t.eq((e.insist, "Tick the box" in str(e), q.u.running(q.root), bool(q.u.candidate(q.root))), (True, True, "", True), "nothing begins until they say they know")
    got = p.chosen(B, NEW, env={**ENV, "conda": {"python": "python=3.13"}})
    t.eq(("different Python" in got["refused"], bool(refused(p.u.begin, p.root))), (True, True), "another Python stops it before anything")
    r = Parseh(t, B, NEW, at="r", formats=A087)
    t.eq(r.chosen(A, OLD)["needs_insist"], False, "with words alone nobody is asked")
    write(r.root, {"texts/persian/0123456789ab.json": b"{}"})
    got = r.u.plan(r.root)
    t.eq((got["needs_insist"], [x["name"] for x in got["formats"]["lowered"]], "Texts shelf" in r.page()), (True, ["parseh-texts"], True), "with texts they are, and the page names them")


@test("an update begins")
def _(t):
    p = Parseh(t)
    p.chosen()
    p.job = p.u.begin(p.root, back_to="/books/?x=1", server={"restart": "self"})
    t.eq((p.u.running(p.root), p.u.state(p.root)["phase"], p.u.candidate(p.root), p.job["back_to"]), (p.job["id"], "stop", None, "/books/?x=1"), "it is written down, with the page to come back to")
    t.eq([x for x in ("job.json", "release.zip", "manifest.json", "old-manifest.json") if not p.copy(x).is_file()], [], "with all it needs")
    t.eq(p.at(p.u.WORK, "helper.py").read_bytes() == (ROOT / "lib/updater.py").read_bytes(), True, "and a helper that no update replaces")
    t.eq(bool(refused(p.u.begin, p.root)), True, "one at a time")
    t.eq([p.u._clean_page(x) for x in ("//evil.example/x", "https://evil.example/")], ["", ""], "it comes back to no other site")
    with mock.patch.dict(os.environ, {"PARSEH_UPDATE_JOB": p.job["id"]}):
        t.eq((p.u.finish_first(p.root), "PARSEH_UPDATE_JOB" in os.environ, p.u.running(p.root)), (False, False, p.job["id"]), "the server the helper starts does not wait for the helper")
    names = {a.name.split(".")[0] for n in ast.parse((ROOT / "lib/updater.py").read_text(encoding="utf-8")).body if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
    t.eq(names - set(sys.stdlib_module_names), set(), "it needs nothing of Parseh's to run")


@test("an update applied")
def _(t):
    p = Parseh(t)
    write(p.root, {"lib/parseh.css": b"/* by hand */\n", "docs/new.md": b"my own notes\n"})
    stamp = {r: os.utime(p.at(r), (1700000000 + n,) * 2) or p.at(r).stat().st_mtime_ns for n, r in enumerate(MINE)}
    p.chosen()
    p.job = p.u.begin(p.root, back_to="/books/")
    t.eq(p.helper(), 0, "it ends well")
    t.eq((p.not_as(B), json.loads(p.at(p.u.MANIFEST).read_text())["version"]), ([], NEW), "every file is the new version's")
    t.eq([x for x in ("lib/retired.py", "lib/deep") if p.at(x).exists()], [], "what it no longer has is gone, its folder too")
    t.eq(([r for r in MINE if p.at(r).read_bytes() != MINE[r] or p.at(r).stat().st_mtime_ns != stamp[r]], sorted(x.relative_to(p.root).as_posix() for x in p.at("stt").rglob("*") if x.is_file())), ([], sorted(r for r in MINE if r.startswith("stt/"))), "the person's things were not touched")
    t.eq([p.copy("backup", r).read_bytes() for r in ("lib/parseh.css", "docs/new.md", "lib/retired.py")], [b"/* by hand */\n", b"my own notes\n", A["lib/retired.py"]], "what it wrote over is kept")
    t.eq(json.loads(p.copy("backup", p.u.MANIFEST).read_text())["files"], p.m["files"], "with the list of the version before")
    r = p.report
    t.eq({k: r[k] for k in ("ok", "edited", "foreign", "added", "back_to")} | {"deleted": sorted(r["deleted"])}, {"ok": True, "edited": ["lib/parseh.css"], "foreign": ["docs/new.md"], "added": ["lib/new.py"], "back_to": "/books/", "deleted": ["lib/deep/only.py", "lib/retired.py"]}, "it tells all it did")
    st = p.u.state(p.root)
    t.eq((st["phase"], {s["id"]: s["state"] for s in st["steps"]}["replace"], p.u.running(p.root), p.at(p.u.WORK, "lock.json").exists()), ("done", "done", "", False), "and that it is done")
    t.eq(p.asked, [["sh", "build.sh", "--html"]], "the readers were built again")
    t.eq((p.copy("content").exists(), p.u.content_copies(p.root)), (False, []), "no copy of small files: they are written as before")
    q = Parseh(t, at="q")
    code, r = q.update(A, OLD)
    t.eq((code, r["ok"], r["direction"], r["written"], r["deleted"], q.not_as(A), json.loads(q.copy("backup", q.u.MANIFEST).read_text())["files"] == q.m["files"]), (0, True, "same", 0, [], [], True), "the same version again: nothing to write, and it can still be undone")
    listed = Parseh(t, {**A, "words/fa-en/pair.json": b"{}"}, at="r")
    listed.at("words/fa-en/pair.json").write_bytes(b"mine")
    t.eq((listed.update()[0], listed.at("words/fa-en/pair.json").read_bytes()), (0, b"mine"), "a list that once named a person's file takes it away no more")


@test("an update undone")
def _(t):
    p = Parseh(t)
    p.update()
    t.eq((p.helper("rollback"), p.not_as(A), p.at("lib/new.py").exists(), p.not_as(MINE)), (0, [], False, []), "asked to: every file as before")
    os.chmod(p.at("lib/deep"), 0o555)
    try:
        code, r = p.update()
    finally:
        os.chmod(p.at("lib/deep"), 0o755)
    said = "It stopped while replacing Parseh's files: this computer did not let it change a file."
    t.eq((code, r["ok"], r["rolled_back"], r["error"], p.not_as(A), p.not_as(MINE)), (1, False, True, said, [], []), "a file that could not be changed: undone by itself")
    t.eq((r["error_detail"].startswith("PermissionError: [Errno 13]"), "lib/deep/only.py" in r["error_detail"]), (True, True), "Python's line is kept, and names the file")
    st, page = p.u.state(p.root), p.page()
    t.eq((st["said"], {s["id"]: (s["state"], s["detail"]) for s in st["steps"]}["replace"]), ("The update did not happen. " + said, ("failed", r["error_detail"])), "the step it stopped at says so")
    t.has(page, html.escape("The update to a0.3.3 did not happen. " + said), "the page says it in words")
    t.eq(('<p class="tech" data-report-detail>PermissionError: [Errno 13]' in page, "PermissionError" in page.split("data-report=")[1].split("</p>")[0]), (True, False), "and Python's line beneath, not among them")


@test("the computer goes off half way")
def _(t):
    for what, broken in (("carried on", False), ("its zip gone, undone", True)):
        p = Parseh(t, at="p%d" % broken)
        p.chosen()
        p.job = p.u.begin(p.root)
        t.eq((p.helper(dies=2), bool(p.not_as(A)), bool(p.not_as(B)), p.u.running(p.root)), ("off", True, True, p.job["id"]), "neither version, and known to be so; then " + what)
        if broken:
            p.copy("release.zip").unlink()
        code = p.helper("resume")
        r = p.report
        t.eq((p.not_as(A if broken else B), p.at("lib/new.py").exists(), p.not_as(MINE), p.u.running(p.root)), ([], not broken, [], ""), "the next start: " + what)
        t.eq((code, r["ok"], r["resumed"], bool(r.get("rolled_back")), p.u.state(p.root)["phase"], p.asked), ((1, False, True, True, "rolled-back", []) if broken else (0, True, True, False, "done", ["later"])), "and says so: " + what)


@test("a way of writing changes: the small files are copied first")
def _(t):
    sched, prefs = "exercises/english/d/schedule/0123456789ab.json", "config/prefs.json"
    p = Parseh(t, B, NEW, at="down", formats={**FORMATS, "parseh-schedule": 2})
    code, r = p.update(A, OLD, insist=True)
    t.eq((code, p.not_as(A), p.at("lib/new.py").exists(), p.not_as(MINE)), (0, [], False, []), "going back: the older version, whole")
    p = Parseh(t)
    code, r = p.update(B, NEW, formats={**FORMATS, "parseh-schedule": 2, "parseh-words": 2})
    t.eq((code, sorted(p.job["raised"]), r["content_copy"]), (0, ["parseh-schedule", "parseh-words"], str(p.copy("content"))), "going up")
    kept = {x.relative_to(p.copy("content")).as_posix(): x.read_bytes() for x in p.copy("content").rglob("*") if x.is_file()}
    t.eq({k: v for k, v in kept.items() if k in MINE}, SMALL, "all of them, their words too, and nothing large")
    log = p.copy("journal.jsonl").read_text()
    t.eq(log.index('"content"') < log.index('"backup"'), True, "before anything else")
    since = "exercises/english/d/schedule/since.json"
    write(p.root, {sched: b'{"migrated": "badly"}', prefs: b"{}", since: b"{}"})
    c = p.u.content_copies(p.root)
    t.eq(([(x["id"], x["from"], x["to"]) for x in c], "raised" in c[0]["why"]), ([(p.job["id"], OLD, NEW)], True), "the copy is listed, with why it was made")
    t.eq(['data-put-back="%s"' % p.job["id"] in p.page(), "Copies of your small files" in p.page()], [True] * 2, "the page offers to put it back")
    got = p.u.put_back_content(p.root, p.job["id"])
    t.eq((got["kept"], p.not_as(MINE), p.at(since).exists()), (2, [], True), "put back; a file made since stays")
    t.eq([Path(got["aside"], x).read_bytes() for x in (sched, prefs)], [b'{"migrated": "badly"}', b"{}"], "what it wrote over is kept too")
    t.eq(("Put back" in p.page(), bool(refused(p.u.put_back_content, p.root, "no-such-job"))), (True, True), "the page says it was; another is not there")


def taken(t, at="parseh"):
    """The person's own docs/new.md, whose name the new version ships: taken by the update to it."""
    p = Parseh(t, at=at)
    write(p.root, {"docs/new.md": YOURS})
    os.chmod(p.at("docs/new.md"), 0o600)
    os.utime(p.at("docs/new.md"), (1700000000,) * 2)
    p.update()
    p.up = p.job["id"]
    return p, p.at("docs/new.md")


@test("a file of the person's that an update took, given back")
def _(t):
    p, f = taken(t)
    t.eq((p.report["foreign"], f.read_bytes()), (["docs/new.md"], B["docs/new.md"]), "the new version's took its place")
    got, page = p.chosen(A, OLD), p.page()
    t.eq((got["back"], got["gone"], got["held"], "docs/new.md" in got["delete"]), ([["docs/new.md", NEW]], [], [], True), "going back, the plan says it comes back")
    for what, x in (("as theirs", "Yours, put back: a0.3.2 does not ship these names"), ("from which update", "docs/new.md (replaced by the update to a0.3.3)"), ("counted apart", "1 to delete, "), ("and by itself", "and 1 of yours put back.")):
        t.has(page, x, "the page tells it: " + what)
    t.lacks(page.split("Deleted, because a0.3.2 does not ship them")[1].split("</details>")[0], "docs/new.md", "and not as deleted")
    p.job = p.u.begin(p.root)
    t.eq((p.helper(), f.read_bytes(), oct(f.stat().st_mode & 0o777), int(f.stat().st_mtime)), (0, YOURS, "0o600", 1700000000), "it is back as it was, with its day")
    r = p.report
    t.eq((r["put_back"], r["put_back_gone"], r["put_back_held"], p.not_as(A), p.copy("backup/docs/new.md").read_bytes()), ([["docs/new.md", NEW]], [], [], [], B["docs/new.md"]), "it is told, and the other is kept")
    t.has(p.page(), "Yours again: put back as they were before an update replaced them", "the page says it is theirs again")
    p.helper("rollback")
    t.eq((f.read_bytes(), p.u.yours_taken(p.root)["docs/new.md"]["job"], p.chosen(A, OLD)["back"]), (B["docs/new.md"], p.up, [["docs/new.md", NEW]]), "that undone, theirs waits where it was")
    p.job = p.u.begin(p.root)
    p.helper()
    p.update()
    t.eq((p.report["foreign"], p.copy("backup/docs/new.md").read_bytes(), p.u.yours_taken(p.root)["docs/new.md"]["job"]), (["docs/new.md"], YOURS, p.job["id"]), "updated again it is taken again, and kept again")


@test("a file of the person's that cannot be given back")
def _(t):
    p, f = taken(t)
    for v in (NEXT, "a0.3.5", "a0.3.6"):
        p.update({**B, "VERSION": v.encode() + b"\n"}, v)
    jobs = os.listdir(p.at(p.u.WORK, "jobs"))
    t.eq((len(jobs), p.up in jobs, json.loads(p.at(p.u.WORK, "taken.json").read_text())["gone"]["docs/new.md"]["to"]), (3, False, NEW), "three updates later its copy is gone, and that is written down")
    got = p.chosen(A, OLD)
    t.eq((got["back"], got["gone"], "Yours once, and not put back" in p.page()), ([], [["docs/new.md", NEW]], True), "the plan says so before anything")
    p.job = p.u.begin(p.root)
    t.eq((p.helper(), p.report["put_back"], p.report["put_back_gone"], f.exists()), (0, [], [["docs/new.md", NEW]], False), "so does the report")
    t.has(p.page(), "Yours once, and not put back: the copy kept when an update replaced them is gone (only the last three updates keep theirs)", "and the page, with why")
    p.update()
    got = p.chosen(A, OLD)
    t.eq((got["back"], got["gone"]), ([], []), "it is said once")
    q, f = taken(t, "q")
    _code, r = q.update({**A, "VERSION": b"a0.3.4\n", "docs/new.md/inside.md": b"# in\n"}, NEXT)
    held = str(q.at(q.u.WORK, "jobs", q.up, "backup/docs/new.md"))
    t.eq((r["put_back_held"], f.is_dir(), Path(held).read_bytes(), "Yours, still in that update's copy" in q.page()), ([["docs/new.md", NEW, held]], True, YOURS, True), "where a folder has its name it stays in its copy, and they are told where")


@test("the page while Parseh is down")
def _(t):
    import http.server
    import updater

    class Nowhere:
        def __init__(self, _at, handler):
            self.handler = handler
        __getattr__ = lambda self, _k: lambda *_a, **_kw: None
    a = type("A", (), {"st": {"id": "j", "phase": "replace", "said": "Replacing: 3 of 9", "done": 3, "total": 9}, "job": {"from": OLD, "to": NEW}})()
    with mock.patch.object(http.server, "ThreadingHTTPServer", Nowhere):
        s = updater._StatusServer(a, "127.0.0.1", 8000, "http", None)
        t.clock.rest()

    def ask(line, who="127.0.0.1"):
        w = door._Wire((line + " HTTP/1.0\r\n\r\n").encode())
        s.httpd.handler(w, (who, 5000), s.httpd)
        return door.Answer(bytes(w.heard))
    r = ask("GET /settings/api/update/state")
    t.eq((r.status, r.json["helper"], r.json["update"]["done"]), (200, True, 3), "the page that asked for it follows it")
    r = ask("GET /books/")
    t.eq((r.status, [x in r.text for x in ("being updated", OLD, NEW, "3 of 9", "http-equiv=refresh")]), (503, [True] * 5), "any other says what is happening, and comes back by itself")
    t.eq((ask("POST /__prefs").status, ask("GET /settings/api/update/state", "192.168.1.9").status, ask("GET /settings/api/ping").json["updating"]), (503, 503, True), "nothing is saved meanwhile, and no other device follows it")


@test("GitHub's newest release")
def _(t):
    import project
    p, data = Parseh(t), make(B, NEW)[0]
    base = "https://github.com/x/"

    def github(tag=NEW, assets=True, sha=None, zipped=data, status=None):
        def answer(*_a):
            if status:
                raise urllib.error.HTTPError(project.FEED, status, "no", {}, io.BytesIO(b"{}"))
            n = "parseh-%s.zip" % tag
            return json.dumps({"tag_name": tag, "name": tag, "body": "### Changed", "assets": [{"name": n, "size": len(data), "browser_download_url": base + n}, {"name": n + ".sha256", "browser_download_url": base + n + ".sha256"}] if assets else []}).encode()
        web.SITES[:] = []
        web.answers((r"releases/latest$", answer), (r"\.sha256$", ("%s  x\n" % (sha or hashlib.sha256(data).hexdigest())).encode()), (r"\.zip$", zipped))
    github()
    s = p.u.check(p.root)
    kept = json.loads(p.at("config/updates.json").read_text())
    t.eq((s["error"], s["latest"]["version"], s["latest"]["size"], kept["_format"], kept["daily"]), ("", NEW, len(data), p.u.STORE_FORMAT, False), "it is asked for, and kept")
    p.u.fetch(p.root, s["latest"])
    c = p.u.candidate(p.root)
    t.eq((c["version"], c["source"], c["sha256"], p.u.plan(p.root)["direction"]), (NEW, "github", hashlib.sha256(data).hexdigest(), "newer"), "it is taken, and held to its own sum")
    p.u.discard(p.root)
    github(sha="0" * 64)
    t.has(str(refused(p.u.fetch, p.root, s["latest"])), "not the file Parseh expects", "another file is refused")
    t.eq(p.u.candidate(p.root), None, "and not kept")
    github(zipped=web.LOST)
    e = refused(p.u.fetch, p.root, s["latest"])
    t.eq((str(e), bool(e.detail)), ("The release could not be downloaded to the end. What came is kept, and getting it again carries on from there.", True), "one that breaks off is said so")
    for what, k, why in (("none is there", {"status": 404}, "No release of Parseh has been published"), ("asked too often", {"status": 403}, "asks Parseh to wait"), ("with no sum", {"assets": False}, "checksum"), ("of no version", {"tag": "v1.0-beta"}, "not a version")):
        github(**k)
        t.has(str(refused(p.u.latest)), why, "in words: " + what)
    web.SITES[:] = []
    web.answers((r"releases/latest$", web.REFUSED))
    e = refused(p.u.latest)
    t.eq(("could not be reached" in str(e), [x for x in ("Error", "Errno", "urlopen") if x in str(e)], "Errno" in e.detail), (True, [], True), "nobody answers: Python's line is apart")
    t.eq((p.u.settings(p.root)["daily"], p.u.due(p.root)), (False, False), "it looks by itself only when asked to")
    p.u.save_settings(p.root, daily=True)
    t.eq(p.u.due(p.root), False, "once a day: not again now")
    t.clock.move(p.u.DAY)
    t.eq(p.u.due(p.root), True, "tomorrow it does")


API = "/settings/api/update/"


def served(t):
    d = t.door()
    p = Parseh(t, mine={})
    d.serve.ROOT = p.root
    return d, p


@test("the update page of a computer")
def _(t):
    d, p = served(t)
    data = make(B, NEW)[0]
    send = lambda body=data, **h: d.post(API + "upload?name=parseh-a0.3.3.zip", body, headers={"Content-Type": "application/zip", **{k.replace("_", "-"): v for k, v in h.items()}})
    page = d.get("/settings/").text
    t.eq(['href="/settings/update/"' in page, "Updating Parseh" in page], [True] * 2, "Settings leads to it")
    r = send(b"PK\3\4no")
    t.eq((r.status, "not a zip" in r.json["error"]), (400, True), "a zip that is none is refused in words")
    for what, h in (("said to be text", {"Content_Type": "text/plain"}), ("from another site", {"Origin": "https://evil.example", "Sec_Fetch_Site": "cross-site"}), ("from nowhere", {"Origin": "null", "Sec_Fetch_Site": "cross-site"})):
        t.eq((send(**h).status, p.u.candidate(p.root)), (403, None), "only Parseh's own page may send one: " + what)
    t.eq(d.post(API + "apply", b'{"insist": true}', headers={"Content-Type": "text/plain;charset=UTF-8"}).status, 403, "nor begin")
    r = send()
    t.eq((r.status, r.json["ok"], r.json["candidate"]["version"]), (200, True, NEW), "a good one is taken")
    st = d.get(API + "state").json
    t.eq((d.get(API + "plan").json["direction"], st["helper"], st["candidate"]["version"]), ("newer", False, NEW), "it waits, with its plan")
    page = d.get("/settings/update/").text
    t.eq([x in page for x in ("Update to a0.3.3", "data-yes", "lib/retired.py")], [True] * 3, "the page says what it would do")
    port, stopped, began = d.serve.RUN["port"], [], []
    d.serve.RUN["port"] = None
    r = d.post(API + "apply")
    t.eq((r.status, "cannot stop and start again" in r.json["error"], p.u.running(p.root)), (409, True, ""), "a server nobody could start again does not begin")
    d.serve.RUN["port"] = port

    def cannot(*_a):
        raise PermissionError(13, "Permission denied")
    with mock.patch.object(p.u, "launch", cannot):
        r = d.post(API + "apply")
    t.eq((r.status, r.json["error"], p.u.running(p.root), bool(p.u.candidate(p.root))), (500, "The update could not be started: this computer did not let it change a file.", "", True), "a helper that does not start: said, and all as before")
    with mock.patch.object(p.u, "launch", lambda _r, job: began.append(job)), mock.patch.object(door._Nobody, "shutdown", lambda _s: stopped.append(1)):
        r = d.post(API + "apply", {"from": "/books/"})
        t.clock.move(1)
    t.eq((r.status, r.json["job"], began[0]["back_to"], began[0]["server"]["port"], began[0]["server"]["restart"], stopped), (200, p.u.running(p.root), "/books/", port, "self", [1]), "yes: the helper has it, with how to start Parseh again, and Parseh stops")
    p.u.undo_begin(p.root, began[0])
    d.serve.RUN.update(again=True, update=False)
    web.answers((r"releases/latest$", web.REFUSED))
    r = d.post(API + "check")
    t.eq((r.status, "Errno" in r.json["error"], "Errno" in r.json["detail"]), (502, False, True), "GitHub not there: in words, the line apart")
    t.has(d.get("/settings/update/").text, '<span class="tech">', "the page has it small")


@test("the update page of a device let in")
def _(t):
    import network
    import settingspage
    d, p = served(t)
    p.chosen()
    for k, v in {"where": lambda ip, doc=None: network.LAN, "may_connect": lambda ip, doc=None: True, "let_in": lambda *a, **k: True, "needs_code": lambda ip, doc=None: False}.items():
        setattr(network, k, v)
    no = settingspage.refusal("parseh.update")
    for route in ("apply", "upload", "fetch", "discard", "stop"):
        r = d.post(API + route)
        t.eq((r.status, r.json["error"]), (403, no), "it may not: " + route)
    r = d.post(API + "daily", {"on": True})
    t.eq((r.status, r.json["daily"], bool(p.u.candidate(p.root))), (200, True, True), "it may ask for the daily look, and what waits still waits")
    page = d.get("/settings/update/").text
    t.eq([x in page for x in ('data-lock="parseh.update"', "An update replaces Parseh itself.", '<button type="button" class="go newer" data-go', "data-zip aria-label")], [True, True, False, False], "it is told why, and given no button")


@test("the ways Parseh is started finish an update first")
def _(t):
    raw = (ROOT / "serve.bat").read_bytes()
    lines = [x for x in raw.decode().split("\r\n") if "lib\\launcher.py %*" in x and not x.startswith("rem")]
    t.eq((b"\n" in raw.replace(b"\r\n", b""), len(lines), "exit /b" in lines[0]), (False, 1, True), "Windows' reads how it ended on the same line, for the file changes under it")
    s = (ROOT / "serve.py").read_text(encoding="utf-8")
    t.eq((s.index("updater.finish_first(") < s.index("import books as booklib"), "sys.exit(updater.LAUNCHER_EXIT)" in s), (True, True), "the server, before it reads a line of what is half replaced")
