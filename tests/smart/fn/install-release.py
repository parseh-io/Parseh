# SPDX-License-Identifier: GPL-3.0-or-later
"""A RELEASE (lib/release.py, .github/workflows/release.yml): what its tag, VERSION, the change log and What's new must agree on, what the
builder refuses, the zip and its list, two builds compared.  Git is a small one in memory; the real one, over this very checkout:
journey/install-release.mjs."""
import hashlib
import io
import json
import re
import tarfile
import zipfile
from unittest import mock

import changelog
import release as R
from fn import ROOT, test

V, COMMIT, WHEN = "a0.0.1", "c" * 40, 1767323045             # 2 January 2026, 03:04:05
DESCRIBED = {"data_formats": {"parseh-schedule": 1}, "environment": {"conda": {"python": "python=3.12"}, "pip": {"numpy": "numpy>=1.24"}}}
LOG = "## [a0.0.2] - unreleased\n### Added\n- the next\n\n## [a0.0.1] - 2026-01-02\n### Added\n- the first\n### Fixed\n- a bug\n\n## [a0.0.0] - 2025-12-31\n- the start\n"
DATED = LOG.replace("unreleased", "2026-02-03")
sha = lambda b: hashlib.sha256(b).hexdigest()


def whats_new(*heads):
    return "---\ntitle: What changed\n---\n\n" + "".join("## %s\n\nwhat it brought\n\n" % h for h in heads) + "## Before %s\n\nwhat came first\n" % heads[-1].split(" ")[0]


def said_of(log):
    try:
        return whats_new(*("%s — %s" % (s.version, changelog.said(s.date)) for s in changelog.parse(log)))
    except changelog.ChangelogError:
        return None


def whole(version=V):
    """{path: bytes}: all a release must have."""
    files = {p: b"%s\n" % p.encode() for p in (*R.MUST_SHIP, *R.RUNNABLE, *(f + ".gitkeep" for f in R.MUST_HOLD), "lib/a.py")}
    files.update({p: b"@echo off\r\n" for p in files if p.endswith(".bat")})
    return {**files, "VERSION": version.encode() + b"\n"}


class Git:
    """A repository in memory: its commits, and what is not committed."""
    n = 0

    def __init__(self, t, files, run=R.RUNNABLE):
        self.t, self.commits, self.dirty, self.run = t, {COMMIT: files}, ([], []), run

    def tar(self, files, prefix):
        out = io.BytesIO()
        with tarfile.open(fileobj=out, mode="w") as tf:
            for rel, data in files.items():
                i = tarfile.TarInfo(prefix + rel)
                i.mode, i.size = 0o775 if rel in self.run else 0o664, len(data)
                tf.addfile(i, io.BytesIO(data))
        return out.getvalue()

    def build(self, ref="HEAD", **kw):
        """-> (the refusal, or what was built; what was said; the folder)."""
        said, Git.n = [], Git.n + 1
        out = self.t.tmp / ("dist%d" % Git.n)
        names = {"HEAD": list(self.commits)[-1], **{c: c for c in self.commits}, "first": list(self.commits)[0]}
        git = lambda _root, *a, **_k: str(WHEN) if a[0] == "log" else "info/attributes"
        stands = {"_git": git, "commit_of": lambda r, _root: names[r], "read_file": lambda p, r, _root: (lambda b: b and b.decode())(self.commits[names[r]].get(p)),
                  "archive": lambda c, prefix, _root: self.tar(self.commits[c], prefix), "describe": lambda _tree: DESCRIBED, "not_committed": lambda _root: self.dirty}
        with mock.patch.multiple(R, **stands):
            try:
                return R.build(ref, out=str(out), root=str(self.t.tmp), say=said.append, **kw), "\n".join(said), out
            except R.Refused as e:
                return str(e), "\n".join(said), out


def refused(what, *a, **k):
    try:
        what(*a, **k)
    except R.Refused as e:
        return str(e)
    return ""


@test("the zip and its list")
def _(t):
    files = whole()
    got, said, out = Git(t, files).build()
    name, prefix = "parseh-%s.zip" % V, "parseh-%s/" % V
    data = (out / name).read_bytes()
    t.eq((sorted(p.name for p in out.iterdir()), (out / (name + ".sha256")).read_text(), got["sha256"]), ([name[:-4] + ".manifest.json", name, name + ".sha256"], "%s  %s\n" % (sha(data), name), sha(data)), "the zip, its sum and its list, each by its version")
    t.eq((name in said, sha(data) in said, "NOT IN THIS BUILD" in said), (True, True, False), "it says what it built")
    with zipfile.ZipFile(out / name) as z:
        m = json.loads(z.read(prefix + R.MANIFEST))
        here = {n[len(prefix):]: z.getinfo(n) for n in z.namelist() if not n.endswith("/")}
        t.eq((z.namelist()[0], [n for n in z.namelist() if not n.startswith(prefix)], z.namelist()[-1], z.comment.decode()), (prefix, [], prefix + R.MANIFEST, COMMIT), "all in one folder, its list last, the commit on it")
        t.eq(({r: z.read(prefix + r) for r in here if r != R.MANIFEST} == files, [f for f in R.MUST_HOLD if prefix + f not in z.namelist()]), (True, []), "every file, and every folder Parseh writes in")
        t.eq({r: (oct(i.external_attr >> 16 & 0o777), i.create_system) for r, i in here.items() if (i.external_attr >> 16 & 0o777, i.create_system) != (0o755 if r in R.RUNNABLE else 0o644, 3)}, {}, "what is run can be run, whoever committed it")
        t.eq({r: e for r, e in m["files"].items() if e != {"sha256": sha(files[r]), "size": len(files[r]), "mode": "0755" if r in R.RUNNABLE else "0644"}}, {}, "the list has each file's sum, size and mode")
        t.eq((set(m["files"]) ^ set(files), {k: v for k, v in m.items() if k != "files"}), (set(), {"format": "parseh-release/1", "version": V, "commit": COMMIT, "built": "2026-01-02T03:04:05Z", **DESCRIBED}), "and what the release is")
        t.eq(z.read(prefix + R.MANIFEST), (out / (name[:-4] + ".manifest.json")).read_bytes(), "the same list beside it")
    again, _said, two = Git(t, files).build()
    t.eq((again["sha256"], R.compare(str(out / name), str(two / name))[0]), (got["sha256"], True), "the same commit gives the same bytes")


@test("what it says of work that is not in it")
def _(t):
    g = Git(t, whole())
    g.commits["d" * 40] = whole("a0.0.2")
    g.dirty = (["serve.py"], ["lib/new.py"])
    _got, said, _o = g.build()
    t.eq([x in said for x in ("NOT IN THIS BUILD", "changed  serve.py", "new  lib/new.py", "parseh-a0.0.2.zip")], [True] * 4, "what is not committed is named")
    got, said, _o = g.build("first")
    t.eq((got["manifest"]["version"], got["manifest"]["commit"], "NOT IN THIS BUILD" in said), (V, COMMIT, False), "an older commit is built as it was")
    g.commits["d" * 40] = {k: v for k, v in whole().items() if k != "serve.py"}
    t.eq([x in g.build()[0] for x in ("serve.py is missing", "2 files are changed or new and not committed")], [True] * 2, "and a refusal says that it may be why")


@test("a rehearsal")
def _(t):
    g = Git(t, whole())
    rc, said, out = g.build(tag=V + "-rc1")
    t.eq((rc["manifest"]["version"], (out / "parseh-a0.0.1-rc1.zip.sha256").read_text().split()[1], "A rehearsal of a0.0.1: its manifest says a0.0.1-rc1" in said), (V + "-rc1", "parseh-a0.0.1-rc1.zip", True), "it has its tag for a name")
    with zipfile.ZipFile(rc["zip"]) as z:
        t.eq(({n.split("/")[0] for n in z.namelist()}, z.read("parseh-a0.0.1-rc1/VERSION")), ({"parseh-a0.0.1-rc1"}, b"a0.0.1\n"), "in its folder too, the program inside the version it rehearses")
    own, said, _o = g.build(tag="refs/tags/" + V)
    same = lambda m: {k: v for k, v in m.items() if k != "version"}
    t.eq((own["manifest"]["version"], "rehearsal" in said, same(own["manifest"]) == same(rc["manifest"])), (V, False, True), "the version's own tag: the same files")
    for tag, why in (("a0.0.2-rc1", "the tag a0.0.2-rc1 rehearses a0.0.2, but VERSION says a0.0.1"), ("a0.0.2", "the tag is a0.0.2, but VERSION says a0.0.1"), (V + "-rc0", "is not a version's")):
        got, _said, out = g.build(tag=tag)
        t.eq((why in got, out.exists()), (True, False), "refused, nothing written: " + tag)
    t.eq([R.prerelease(x) for x in ("a0.3.2-rc1", "refs/tags/a0.3.2-rc10", "a0.3.2", "refs/tags/b1.0")], ["true", "true", "false", "false"], "only a rehearsal is marked one on GitHub")
    t.eq([bool("is not a version's" in refused(R.prerelease, x)) for x in ("v0.3.2", "a0.3.2-rc", "latest", "")], [True] * 4, "what is no version has no mark")


@test("what a release may not be")
def _(t):
    def why(change=None, less=(), run=R.RUNNABLE):
        got, _said, out = Git(t, {**{k: v for k, v in whole().items() if k not in less}, **(change or {})}, run).build()
        return got if isinstance(got, str) and not out.exists() else "BUILT"
    for f in R.MUST_HOLD:
        t.has(why(less=[f + ".gitkeep", *(p for p in R.MUST_SHIP if p.startswith(f))]), f + " is missing: git archive keeps no empty folder", "without a folder Parseh writes in: " + f)
    for f in R.MUST_SHIP:
        t.has(why(less=[f]), "has no VERSION file" if f == "VERSION" else f + " is missing", "without " + f)
    mine = ("books/persian/my-book/main.tex", "config/prefs.json", "stt/models/large-v3/model.bin", "arasaac/pictograms/6964.png", "words/fa-en/schedule/x.json", "texts/persian/0123456789ab.json", "youtube/videos/persian/x/video.json", "mt/fa-en/model.bin", "dict/fa.db", "exercises/persian/d/deck.json", "markdown/library/persian/n.md", "analysis/x", "review/x")
    for f in mine:
        t.has(why({f: b"x"}), f + " is somebody's content or settings", "with a person's things: " + f)
    for f in (".tls/key.pem", "tests/test_x.py", "docs/demo.gif", ".github/workflows/release.yml", "dist/old.zip", "tools/x.py", "markdown/latex/x.svg"):
        t.has(why({f: b"x"}), f + " must never ship", "with what never ships: " + f)
    for f in R.RUNNABLE:
        t.has(why(run=[x for x in R.RUNNABLE if x != f]), f + " is not executable", "that could not be started: " + f)
    t.has(why({"install.bat": b"@echo off\n"}), "install.bat has bare LF line endings", "that Windows would misread")
    t.has(why({R.MANIFEST: b"{}"}), R.MANIFEST + " is committed", "with a list of its own")
    for v, x in ((b"the next one\n", "'the next one' is not a version"), (b"a0.0.1-rc1\n", "a rehearsal's name")):
        t.has(why({"VERSION": v}), x, "of no version: " + v.decode().strip())
    link = io.BytesIO()
    with tarfile.open(fileobj=link, mode="w") as tf:
        i = tarfile.TarInfo("p/x")
        i.type, i.linkname = tarfile.SYMTYPE, "y"
        tf.addfile(i)
    t.has(refused(R.unpack, link.getvalue(), "p/"), "x is a link", "with a link, which Windows cannot keep")


@test("two builds compared")
def _(t):
    got, _said, out = Git(t, whole()).build()
    good, prefix = got["zip"], "parseh-%s/" % V

    def packed(name, change=lambda n, b: b, system=3, less=()):
        (t.tmp / name).mkdir()
        p = t.tmp / name / "parseh-a0.0.1.zip"
        with zipfile.ZipFile(good) as a, zipfile.ZipFile(p, "w") as z:
            for i in a.infolist():
                if i.filename[len(prefix):] in less:
                    continue
                c = zipfile.ZipInfo(i.filename, i.date_time)
                c.create_system, c.external_attr = system, i.external_attr if system == 3 else 0
                z.writestr(c, change(i.filename[len(prefix):], a.read(i)))
        return str(p)
    ok, said = R.compare(good, str(shutil_copy(good, t.tmp / "b.zip")))
    t.eq((ok, "They agree" in said[0], "byte for byte the same" in said[1]), (True, True, True), "the same")
    ok, said = R.compare(good, packed("bad", lambda n, b: b + b"#" if n == "serve.py" else b))
    t.eq((ok, [x for x in said if "serve.py is not the file its manifest hashed" in x and "/bad/" in x] != []), (False, True), "a file changed, in which of the two")
    p = packed("win", system=0)
    ok, said = R.compare(good, p)
    t.eq((ok, said[0]), (False, "%s: install.sh has lost the mode its manifest gives it (0755)" % p), "packed again on Windows: what could be run is said first")
    ok, said = R.compare(good, packed("less", less=["LICENSE"]))
    t.eq((ok, any("LICENSE is in the manifest and not in the zip" in x for x in said)), (False, True), "a file gone from the zip")
    other = json.loads(json.dumps(got["manifest"]))
    other["files"]["serve.py"]["sha256"] = "0" * 64
    del other["files"]["LICENSE"]
    for n, m in (("mine.json", got["manifest"]), ("theirs.json", other)):
        (t.tmp / n).write_text(json.dumps(m))
    ok, said = R.compare(str(t.tmp / "mine.json"), str(t.tmp / "theirs.json"))
    t.eq((ok, said), (False, ["only in mine.json: LICENSE", "not the same file: serve.py"]), "two lists alone")


def shutil_copy(a, b):
    b.write_bytes(open(a, "rb").read())
    return b


@test("the tag, the version, the change log and What's new agree")
def _(t):
    n = [0]

    def tree(version, log, page=None):
        n[0] += 1
        d = t.tmp / str(n[0])
        page = said_of(log) if page is None else page
        for rel, x in {"VERSION": version + "\n", "CHANGELOG.md": log, **({changelog.GUIDE_PAGE: page} if page else {})}.items():
            (d / rel).parent.mkdir(parents=True, exist_ok=True)
            (d / rel).write_text(x, encoding="utf-8")
        return str(d)
    first, V2 = LOG.split("\n\n", 1)[1], "a0.0.2"
    ok = [(V, V, first, None), ("refs/tags/" + V, V, first, None), (V2, V2, DATED, None), (V2 + "-rc2", V2, DATED, None), (V2 + "-rc1", V2, LOG, None), ("refs/tags/a0.0.2-rc12", V2, LOG, None), (V2 + "-rc1", V2, DATED, said_of(LOG))]
    t.eq([R.check(tag, root=tree(*x)) for tag, *x in ok], [x[1] for x in ok], "they do, a rehearsal before its day is written too")
    page = "the guide's What's new"
    without = whats_new("a0.0.1 — 2 January 2026", "a0.0.0 — 31 December 2025")
    empty = lambda log: log.replace("- the next\n", "")
    for what, tag, v, log, p, why in (
            ("another tag", "a0.0.3", V2, DATED, None, ["the tag is a0.0.3, but VERSION says a0.0.2"]), ("a log one version ahead", V, V, DATED, None, ["newest section is a0.0.2, but VERSION says a0.0.1"]), ("a log with no versions", V2, V2, "no headings\n", None, ["has no version's heading"]),
            ("nothing said of it", V2, V2, empty(DATED), None, ["section is empty"]), ("a version twice", V2, V2, DATED + "## [a0.0.1] - 2025-01-01\n- again\n", None, ["a0.0.1 has a section already"]), ("no day in the log", V2, V2, LOG, None, ["still says 'unreleased'"]),
            ("all of it at once", "a0.0.3", V, LOG, None, ["the tag is a0.0.3", "newest section is a0.0.2", "still says 'unreleased'"]), *(("a day spelt " + x, V2, V2, LOG.replace("unreleased", x), None, [" "]) for x in ("Unreleased", "soon", "2026-02-30")),
            ("a rehearsal of another", "a0.0.3-rc1", V2, LOG, None, ["the tag a0.0.3-rc1 rehearses a0.0.3, but VERSION says a0.0.2"]), ("a rehearsal of an older", V + "-rc1", V, LOG, None, ["newest section is a0.0.2, but VERSION says a0.0.1"]), ("a rehearsal nothing is said of", V2 + "-rc1", V2, empty(LOG), None, ["section is empty"]),
            ("rehearsal number none", V2 + "-rc0", V2, LOG, None, ["is not a version's"]), ("a rehearsal misspelt", V2 + "rc1", V2, LOG, None, ["is not a version's"]), ("a guide with no word of it", V2 + "-rc1", V2, LOG, without, [page + " (%s) has no heading for a0.0.2" % changelog.GUIDE_PAGE]),
            ("no guide's page", V2 + "-rc1", V2, LOG, False, ["has no %s, %s" % (changelog.GUIDE_PAGE, page)]), ("a rehearsal in the log", V2 + "-rc1", V2, LOG.replace("[a0.0.2]", "[a0.0.2-rc1]"), None, ["a0.0.2-rc1 is a rehearsal's name"]), ("a rehearsal in VERSION", V2 + "-rc1", V2 + "-rc1", LOG, None, ["a rehearsal's name"]),
            ("no day in the guide", V2, V2, DATED, said_of(LOG), [page + " still says 'a0.0.2 — not yet released' (%s:5)" % changelog.GUIDE_PAGE, "3 February 2026"]), ("another day in the guide", V2, V2, DATED, said_of(DATED).replace("3 February", "4 February"), [page + " says a0.0.2 was released on 4 February 2026", "CHANGELOG.md says 2026-02-03"]),
            ("a day the guide does not write so", V2, V2, DATED, said_of(DATED).replace("3 February", "3 Feb"), ["neither a day as the guide writes one"])):
        got = refused(R.check, tag, root=tree(v, log, p))
        t.eq((bool(got), [x for x in why if x not in got]), (True, []), "refused, and said why: " + what)
    t.lacks(refused(R.check, V2, root=tree(V2, DATED, said_of(LOG))), "CHANGELOG.md's a0.0.2 section", "what is right is not named")
    root = tree(V, LOG)
    t.eq([R.notes(x, root=root) for x in (V, "a0.0.0", V2 + "-rc1", "refs/tags/a0.0.2-rc3")], ["### Added\n- the first\n### Fixed\n- a bug\n", "- the start\n"] + ["### Added\n- the next\n"] * 2, "the notes are its own part of the log, a rehearsal's its version's")
    t.has(refused(R.notes, "a9.9.9", root=root), "no section for a9.9.9", "a version nobody wrote of has none")


@test("the guide goes out compiled")
def _(t):
    no = lambda: refused(R.guide, root=str(t.tmp))
    t.has(no(), "the working tree has no compiled guide (html-guide/site/build.json is missing): compile the guide", "never compiled: refused, with what to do")
    (t.tmp / "html-guide/site").mkdir(parents=True)
    (t.tmp / "html-guide/site/build.json").write_text("{half")
    t.has(no(), "cannot be read: compile the guide", "nor one that broke off")


@test("the guide's own mark: what a compile was made from")
def _(t):
    import guidebuild
    import shutil
    import sys
    sys.path.insert(0, str(ROOT / "html-guide"))
    from engine import fingerprint as F, manifest
    g = t.tmp / "html-guide"
    shutil.copytree(ROOT / "html-guide/engine", g / "engine", ignore=shutil.ignore_patterns("__pycache__", "vendor"))
    for rel in manifest.MODULE_FILES + manifest.RUNTIME_FILES:
        (t.tmp / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, t.tmp / rel)
    (g / "markdown").mkdir()
    (g / "markdown/a.md").write_text("a")
    (g / "markdown/shot.png").write_bytes(b"\x89PNG")
    F.ENGINE, F.GUIDE = g / "engine", g                         # (as when that copy's own build.py runs)
    first = F.fingerprint(g)
    t.eq((F.fingerprint(g), guidebuild._fingerprint(str(g))), (first, first), "the same twice, and for the server that asks it")
    for what, rel in (("a page", "html-guide/markdown/a.md"), ("a new page", "html-guide/markdown/b.md"), ("a picture", "html-guide/markdown/shot.png"), ("the guide's engine", "html-guide/engine/render.py"), ("the studio's drawing", "markdown/app/htmlgen.py")):
        p = t.tmp / rel
        was = p.read_bytes() if p.exists() else None
        p.write_bytes((was or b"") + b"# more\n")
        t.eq(F.fingerprint(g) == first, False, "another when it changes: " + what)
        p.unlink() if was is None else p.write_bytes(was)
    t.eq(F.fingerprint(g), first, "and the same again when it is put back")


@test("the workflow that makes a release on GitHub")
def _(t):
    wf = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
    steps = [s for part in wf.split("\n    steps:\n")[1:] for s in re.split(r"(?m)^      - ", re.split(r"(?m)^(?=  ?\S)", part, maxsplit=1)[0])[1:]]
    order = [next((i for i, s in enumerate(steps) if x in s), None) for x in ("actions/checkout@v4", "actions/setup-python@v5", 'release.py check "$TAG"', "release.py guide", 'release.py build --tag "$TAG" --out dist', 'release.py notes "$TAG" > dist/notes.md', 'release.py prerelease "$TAG"', "releases/tags/$TAG", "select(.draft and", "gh release create")]
    t.eq((None in order, order == sorted(set(order), key=lambda x: x or 0)), (False, True), "it checks, builds, then makes a draft, in this order")
    t.has(steps[order[7]], "exit 1", "one that is published already stops it")
    t.eq([x for x in ('"dist/parseh-$TAG.zip"', '"dist/parseh-$TAG.zip.sha256"', "--draft", '--prerelease="$PRERELEASE"', "--verify-tag", "--notes-file dist/notes.md") if x not in steps[order[-1]]], [], "the draft has the zip, its sum and its notes")
    t.eq((re.findall(r"--prerelease\S*", wf), bool(re.search(r"-rc|\*rc|rc\*", wf.split("\n    steps:\n", 1)[1]))), (['--prerelease="$PRERELEASE"', "--prerelease=false"], False), "lib/release.py alone says what a rehearsal is")
    head = wf.split("\npermissions:", 1)
    t.eq([bool(re.search(x, wf, re.M)) for x in (r'^on:\n  push:\n    tags: \["\*"\]\n  workflow_dispatch:\n    inputs:\n      tag:\n', r"^  release:\n    types: \[published\]\n", r"^  release:\n    # [^\n]*\n    if: github\.event_name != 'release'\n", r"^  full-release:\n    if: github\.event_name == 'release'\n")], [True] * 4, "a tag or a hand starts it; one published starts only the guard")
    t.eq((head[1].startswith("\n  contents: write\n\n"), re.findall(r"(?m)^\s+(?:pages|id-token|actions|packages): write", wf)), (True, []), "it may write releases and nothing else")
    guard = wf.split("\n  full-release:\n", 1)[1]
    t.eq(([x for x in ("TAG: ${{ github.event.release.tag_name }}", "MARKED: ${{ github.event.release.prerelease }}", 'release.py prerelease "$TAG"') if x not in guard], re.findall(r"DELETE|release delete|--prerelease=true|--draft", guard)), ([], []), "the guard can only take the mark off")
    t.eq([s for s in steps if "run:" in s and "${{" in s.split("run:", 1)[1]], [], "no name of a tag is run as a command")
    t.eq(([s for s in steps if re.search(r"unittest|pytest|tests/|\.mjs|deno|playwright", s)], [u for u in re.findall(r"uses: (\S+)", wf) if not re.match(r"^actions/[a-z-]+@v\d+$", u)]), ([], []), "it runs no test and nobody else's steps")
