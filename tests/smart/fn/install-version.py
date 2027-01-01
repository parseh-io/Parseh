# SPDX-License-Identifier: GPL-3.0-or-later
"""WHICH PARSEH THIS IS (lib/version.py): one line of one file, how two versions compare, who says it, the numbers of the shapes
of what it writes; the changelog's and the guide's readers (lib/changelog.py); and a bundle of an older Parseh, which still
installs."""
import ast
import contextlib
import io
import re
import shutil
import zipfile
from pathlib import Path
from unittest import mock

import changelog
import version
from fn import ROOT, test

V = version.VERSION
CODE = [p for top in ("lib", "markdown", "youtube", "html-guide", "tools") for p in (ROOT / top).rglob("*.py")] + list(ROOT.glob("*.py"))
CODE = sorted(p for p in CODE if not {"site", "library", "videos", "node_modules", "__pycache__"} & set(p.relative_to(ROOT).parts))


def refused(ask, *a, **k):
    """What it says as it refuses, or None."""
    try:
        ask(*a, **k)
    except ValueError as e:                                  # (changelog.ChangelogError is one)
        return str(e)
    return None


@test("the file")
def _(t):
    t.eq((ROOT / "VERSION").read_bytes(), V.encode("ascii") + b"\n", "one line, as a shell reads it")
    t.has((ROOT / ".gitattributes").read_text(encoding="utf-8").split("\n"), "VERSION text eol=lf", "git keeps it so on every system")
    at = t.tmp / "VERSION"
    t.has(refused(version.read, t.tmp) or "", "install it again from a release", "a Parseh without one says what to do")
    for text, said in (("a0.3.1\na0.3.0\n", "one line"), ("v0.3.1\n", "not a version"), ("\n", "not a version"), ("", "holds 0"), ("a0.3.2-rc1\n", "rehearsal")):
        at.write_text(text, encoding="utf-8")
        t.has(refused(version.read, t.tmp) or "", said, "refused: %r" % text)
    at.write_bytes(b"a0.3.1\r\n")
    t.eq(version.read(t.tmp), "a0.3.1", "a copy with Windows' line ends is read")


ORDER = ["a0.2.0", "a0.3.0", "a0.3.1", "a0.3.2-rc1", "a0.3.2-rc2", "a0.3.2-rc10", "a0.3.2", "a0.3.9", "a0.3.10-rc1", "a0.3.10", "a0.4.0", "a0.10.0", "a1.0-rc1", "a1.0", "a1.0.1", "a9.0",
         "b0.1-rc1", "b0.1", "b1.0.2", "1.0-rc1", "1.0", "1.0.1", "2.0"]


@test("the order releases come in")
def _(t):
    t.eq(sorted(reversed(ORDER), key=version.parse), ORDER, "numbers as numbers, the letter first, a rehearsal just before its version")
    t.eq([version.compare(a, b) for a, b in (("a0.3.9", "a0.3.10"), ("a0.3.10", "a0.3.9"), ("a0.3.1", "a0.3.1"))], [-1, 1, 0], "two compared")
    t.eq([version.compare("a1.0", "a1.0.0"), version.compare("a1.0-rc1", "a1.0.0-rc1")], [0, 0], "a missing number is a zero")
    t.eq([(version.rc(v), version.base(v)) for v in ("a0.3.2-rc2", "a0.3.2", "1.0-rc3")], [(2, "a0.3.2"), (None, "a0.3.2"), (3, "1.0")], "a rehearsal's number, and the version it rehearses")
    import updater
    t.eq([updater.direction_of(*p) for p in (("a0.3.2-rc1", "a0.3.2"), ("a0.3.2-rc1", "a0.3.2-rc2"), ("a0.3.2", "a0.3.2-rc1"), ("a0.3.1", "a0.3.2-rc1"))],
         ["newer", "newer", "older", "newer"], "an update goes forward from a rehearsal to its version")


NONE = ["", "a", "a1", "v0.3.1", "a0.03.1", "a0.3.1rc1", "c1.0", "A0.3.1", " a0.3.1", "a0.3.", "a.0.3", "a0..3", "ab0.1", "a0.3.1\n", "a0.3.1-rc", "a0.3.1-rc0", "a0.3.1-rc01", "a0.3.1-RC1",
        "a0.3.1-beta1", "a0.3.1-rc1-rc2", "a0.3.1.rc1", "a0.3.1-rc1\n", "a0.3.1_rc1", None, 1.0, 3]


@test("what is no version")
def _(t):
    for name, ask in (("parse", version.parse), ("rc", version.rc), ("base", version.base), ("compare", lambda v: version.compare(v, "a0.3.1"))):
        t.eq([v for v in NONE if refused(ask, v) is None], [], "%s refuses each" % name)
    t.has(refused(version.spelt, "a0.3.2-rc1\n", "VERSION") or "", "it names the version being rehearsed, a0.3.2, and only the tag carries -rc1", "a rehearsal's name in the file is explained")


@test("everything says it")
def _(t):
    d = t.door()
    serve = d.serve
    t.eq(d.get("/licences/").headers["server"].split(" ")[0], "Parseh/" + V, "every answer's header")
    import server as studio
    t.eq(studio.Handler.server_version, "exlex-studio/" + V, "the studio's own")
    out = io.StringIO()
    with mock.patch.dict(serve.RUN, host="127.0.0.1", port=7999, scheme="http", forced_host=""), mock.patch.object(serve, "ADDRESSES", []), contextlib.redirect_stdout(out):
        serve._announce(None, False)
    t.has(out.getvalue().split("\n")[0], "Parseh %s: serving " % V, "the first line of the log")
    import getcorpus
    import getdecomposition
    import getmt
    import getstt
    import getsyn
    for mod in (getmt, getsyn, getcorpus, getdecomposition, getstt):
        t.ok(mod.UA.startswith("Parseh/%s (" % V), "what is fetched is asked for in its name: " + mod.__name__, mod.UA)
    html = d.get("/").text
    browser, mobile = html[html.index('class="hub-browser"'):html.index('class="hub-mobile"')], html[html.index('class="hub-mobile"'):]
    t.has(browser[browser.index('<div class="foot">'):], 'Parseh <span class="ver">%s</span> is free software' % V, "the foot of the first page")
    t.has(mobile, '<p class="m-ver">Parseh %s</p>' % V, "and of the phone's")
    import author
    import project
    links = (project.GITHUB_URL, project.NAME, project.WEBSITE_URL)
    t.has(browser, author.foot_links(*links), "with the links to Parseh's own repository and site")
    t.has(mobile, '<p class="m-by">%s</p>' % author.foot_row(*links), "on the phone too")
    t.has(mobile, 'GPL 3 or later &middot; <a href="/licences/">Licences</a>', "and to the licences")


@test("no source writes a version by hand")
def _(t):
    hand, found = re.compile(r"(?:Parseh|exlex-studio)/[ab]?[0-9]"), []
    for p in CODE:
        tree = ast.parse(p.read_text(encoding="utf-8", errors="replace"))
        docs = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and n.body and isinstance(n.body[0], ast.Expr)}
        found += ["%s:%d" % (p.relative_to(ROOT), n.lineno) for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs and hand.search(n.value)]
    t.eq(found, [], "a stamp is made from the file")
    import project
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    t.eq(re.findall(r"\b[ab]\d+\.\d+(?:\.\d+)?\b", readme), [], "the README names no version")
    t.has(readme, project.LATEST_URL, "and sends to the newest release")


# WHERE A PERSON'S THINGS ARE KEPT, and the shapes Parseh numbers in each; a folder with none keeps no store of Parseh's own
KEPT = {"books/": "book reading timings review annot glossing", "youtube/videos/": "video annotations parts waveform wordtimes pending-transcription glossing", "markdown/library/": "library",
        "exercises/": "exercise-deck schedule", "clips/": "clips", "youtube/anki/": "anki", "texts/": "texts sentences", "words/": "words", "texmf/": "texmf", "dict/": "dictionary", "corpus/": "corpus",
        "mt/": "synonyms", "components/": "components", "arasaac/": "arasaac",
        "config/": "analysis prefs network languages digests wheres updates latex prompts llm lm-likelihood speech backups drafts glosspace online-dictionaries tasks",
        "stt/": "", "llm-scoring/": "", "analysis/": "", "sentmodel/": "", "lexicon/": "", "glossmodel/": "", "review/": "", "dictionary/": ""}
TRAVEL = "bundle shelf narration exercise-shelf latex-theme prompt config everything words-backup words-export texts-backup personal-backup"     # not a store: a file made to be handed on


@test("the shapes of what Parseh writes are numbered")
def _(t):
    import release
    import updater
    named = lambda words: {"parseh-" + w for w in words.split()}
    got, said = version.formats(), " ".join(version.what(f) for f in version.FORMATS)
    t.eq(set(got), set(version.FORMATS), "each has its number")
    t.eq([f for f, n in got.items() if type(n) is not int or n < 1], [], "a whole one")
    stamp, kept, written, stores = re.compile(r"""["'](parseh-[a-z-]+)/(\d+)["']"""), re.compile(r"""["']config["']\s*[,/]\s*["']([\w.-]+)["']"""), {}, set()
    for p in CODE:
        text = p.read_text(encoding="utf-8", errors="replace")
        for f, n in stamp.findall(text):
            written.setdefault(f, set()).add(int(n))
        stores |= set(kept.findall(text))
    written.pop("parseh-release", None)                      # a release's own list, replaced whole by every update
    t.ok(len(written) > 5 and "prefs.json" in stores, "the sources were read", (written, stores))
    t.eq({f: n for f, n in written.items() if n != {got.get(f)}}, {}, "a stamp written anywhere is one of them, with that number")
    t.eq([s for s in sorted(stores) if "config/" + s not in said], [], "so is every file kept in config/")
    t.eq(set(KEPT), set(release.CONTENT), "every folder of a person's things is known here")
    t.eq(set(updater.PERSONAL), set(release.CONTENT), "and to the updater, which never touches one")
    placed = set().union(*map(named, KEPT.values()))
    t.eq((placed - set(got), set(got) - placed - named(TRAVEL)), (set(), set()), "each shape is kept in one of them, or travels")
    t.eq([f for f in ("arasaac/", "stt/") if f in updater.CONTENT], [], "what a button fetches again is not copied before a step back")
    for f, name in (("library", "markdown/library/"), ("anki", "youtube/anki/"), ("timings", "timings.json"), ("review", "review.json"), ("parts", "parts/*.json"), ("waveform", "waveform.json"),
                    ("wordtimes", "wordtimes.json"), ("dictionary", "dict/"), ("corpus", "corpus/"), ("components", "components/")):
        t.has(version.what("parseh-" + f), name, "a person is told of it by name: " + name)
    import bundle
    carried = [n for shape in bundle.SHAPE.values() for n in [f for f in shape["files"] if f.endswith(".json")]
               + [d + "/*.json" for d, exts in shape["dirs"].items() if ".json" in exts and d not in ("source", bundle.NOTES_DIR)]]
    t.ok(len(carried) > 3, "a book and a video carry some", carried)
    t.eq([n for n in carried if n not in said], [], "every one of those is numbered")


@test("the numbers of another Parseh are read without running it")
def _(t):
    for rel, _name, _what in version.FORMATS.values():
        (t.tmp / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, t.tmp / rel)

    def change(rel, was, now):
        p = t.tmp / rel
        text = p.read_text(encoding="utf-8")
        assert was in text, (rel, was)
        p.write_text(text.replace(was, now, 1), encoding="utf-8")
    ours = version.formats()
    change("serve.py", "import threading\n", "raise SystemExit('ran')\n")
    change("lib/prefs.py", "STORE_FORMAT = 1", "STORE_FORMAT = 2")
    change("lib/bundle.py", '"parseh-bundle/3"', '"parseh-bundle/4"')
    theirs = version.formats(str(t.tmp))
    t.eq((theirs["parseh-prefs"], theirs["parseh-bundle"]), (2, 4), "from its text")
    t.eq([version.lowered(*x) for x in ((theirs, ours), (ours, theirs), (ours, ours))], [["parseh-bundle", "parseh-prefs"], [], []], "a step back names what it would take down")
    t.eq(version.lowered(dict(ours, **{"parseh-new": 1}), ours), ["parseh-new"], "and what the other has never heard of")
    change("lib/prefs.py", "STORE_FORMAT = 2", "X = 2")
    t.has(refused(version.formats, str(t.tmp)) or "", "no STORE_FORMAT at its top level", "a number that is not there is said, not guessed")
    change("lib/prefs.py", "X = 2", "STORE_FORMAT = 2")
    change("lib/bundle.py", '"parseh-bundle/4"', '"parseh-bundel/4"')
    t.has(refused(version.formats, str(t.tmp)) or "", "is not parseh-bundle/<number>", "so is one of another name")


LOG = """\
A preamble nobody reads.

## [a0.4.0] - unreleased
### Added
- a thing

## [a0.3.10] - 2026-10-02
### Fixed
- another

## [a0.3.9] - 2026-10-02
### Changed
- a third
"""


@test("the changelog")
def _(t):
    got = changelog.parse(LOG)
    t.eq([(s.version, s.date, s.released, s.line) for s in got], [("a0.4.0", None, False, 3), ("a0.3.10", "2026-10-02", True, 7), ("a0.3.9", "2026-10-02", True, 11)], "its versions, newest first, with their days")
    t.eq((got[0].body, got[2].body), ("### Added\n- a thing", "### Changed\n- a third"), "and what each says")
    for bad, said in (("## [Unreleased]", "not a version's heading"), ("## a0.4.0 - 2026-10-01", "not a version's heading"), ("## [a0.4.0] – 2026-10-01", "not a version's heading"),
                      ("## [a0.4.0] - 1 October 2026", "not a version's heading"), ("## [0.4.0a1] - 2026-10-01", "not a version"), ("## [a0.4.0-rc1] - unreleased", "it is a0.4.0's"),
                      ("## [a0.4.0] - 2026-02-30", "not a day of the calendar"), ("## Notes", "not a version's heading")):
        t.has(refused(changelog.parse, bad + "\n" + LOG) or "", re.compile(":1: .*" + re.escape(said), re.S), "refused, with its line: " + bad)
    two = "## [a0.3.9] - %s\n## [%s] - %s\n"
    for text, said in ((two % ("unreleased", "a0.3.8", "unreleased"), "only the top section may be unreleased"), (two % ("2026-01-02", "a0.3.9", "2026-01-01"), "has a section already"),
                       (two % ("2026-01-02", "a0.3.9.0", "2026-01-01"), "not earlier than it"), (two % ("2026-01-02", "a0.3.10", "2026-01-01"), "not earlier than it"),
                       (two % ("2026-01-02", "a0.3.8", "2026-01-03"), "after a0.3.9 above it"), ("# Changelog\nnothing yet\n", "no version's heading at all")):
        t.has(refused(changelog.parse, text) or "", said, "refused: " + said)
    t.eq([changelog.said(d) for d in ("2026-09-24", "2027-01-05", None)], ["24 September 2026", "5 January 2027", "not yet released"], "a day as a person says it")


@test("this Parseh's changelog")
def _(t):
    got = changelog.read()
    t.eq((changelog.top(), changelog.find(got[-1].version)), (got[0], got[-1]), "it is read, first to last")
    t.ok(changelog.find(V).body, "it says something of this version")
    t.eq([s.version for s in got if s.released and version.compare(s.version, V) > 0], [], "and nothing released is newer")
    try:
        found = changelog.find("a0.0.1")
    except KeyError:
        found = None
    t.eq(found, None, "a version it has not is not made up")


PAGE = ("---\ntitle: What changed\n---\n\n## a0.4.0 — not yet released\n\n### A thing\n\n```markdown\n## not a heading, an example\n```\n\n"
        "## a0.3.10 — 2 October 2026 {#a0310}\n\n## a0.3.9 — 1 October 2026\n\n## Before a0.3.9\n\nwhat came first\n")


@test("the guide's page of what changed")
def _(t):
    heads, before = changelog.whats_new(PAGE)
    t.eq([(h.version, h.date, h.released, h.line) for h in heads], [("a0.4.0", None, False, 5), ("a0.3.10", "2026-10-02", True, 13), ("a0.3.9", "2026-10-01", True, 15)], "its versions, an example's heading left out")
    t.eq((before, changelog.whats_new(PAGE.split("## Before")[0])[1]), ("a0.3.9", None), "and where the story begins, if it says so")
    t.eq(changelog.whats_new(PAGE.replace("\n", "\r\n"))[0], heads, "with Windows' line ends too")
    was = "## a0.3.9 — 1 October 2026"
    for now, said in (("## a0.3.9 - 1 October 2026", "neither a version"), ("## a0.3.9 — 1 Oct 2026", "neither a day"), ("## a0.3.9 — 31 September 2026", "neither a day"), ("## a0.3.9 — soon", "neither a day"),
                      ("## a0.3.9-rc1 — 1 October 2026", "rehearsal"), ("## v0.3.9 — 1 October 2026", "not a version")):
        t.has(refused(changelog.whats_new, PAGE.replace(was, now)) or "", said, "refused: " + now)
    t.has(refused(changelog.whats_new, PAGE + "\n## a0.3.8 — 1 September 2026\n") or "", "comes after 'Before a0.3.9'", "refused: a version after the beginning")
    t.has(refused(changelog.whats_new, PAGE.replace("## Before a0.3.9", "## Before the start")) or "", "not a version", "refused: a beginning that is no version")


@test("the written dictionaries go with a release, how they were made does not")
def _(t):
    import release
    shipped = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "data/written").iterdir() if p.is_file())
    t.ok("data/written/README.md" in shipped and any(p.endswith(".written.tsv") for p in shipped), "they are here", shipped)
    t.eq([p for p in shipped if p not in release.MUST_SHIP], [], "a release without one of them is refused")
    t.eq([p for p in shipped if p.startswith(tuple(release.NEVER + release.CONTENT))], [], "none is among what is left out")
    t.ok("tools/written/x".startswith(tuple(release.NEVER)), "how they were made is")


@test("a bundle of an older Parseh installs")
def _(t):
    import bundle
    t.eq(bundle.SOFTWARE, "Parseh/" + V, "a bundle is stamped with this version")
    book = t.tmp / "own/books/english/mini-en"
    shutil.copytree(ROOT / "tests/fixtures/books/english/mini-en", book, ignore=shutil.ignore_patterns("reader"))
    data, _name = bundle.pack_book(str(book))
    t.eq(bundle.inspect(data, root=str(t.tmp / "own"))["software"], "Parseh/" + V, "and says so when it is read")
    # written by a0.3.0's own code, and kept byte for byte (tests/fixtures/bundles)
    for name, kind, dest in (("mini-en-book.zip", "book", "books/english/mini-en"), ("eN5wX7zA9bC-video.zip", "video", "youtube/videos/english/eN5wX7zA9bC")):
        data, root = (ROOT / "tests/fixtures/bundles" / name).read_bytes(), t.tmp / kind
        root.mkdir()
        what = bundle.inspect(data, root=str(root))
        t.eq([what[k] for k in ("problems", "kind", "software")], [[], kind, "Parseh/1.0"], "an old %s is read" % kind)
        done = bundle.install(data, root=str(root))
        t.eq([done[k] for k in ("ok", "kind", "dir")], [True, kind, dest], "and installed")
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            files = [e for e in z.namelist() if e != bundle.MANIFEST and not e.endswith("/")]
            t.eq([e for e in files if Path(root, dest, e.split("/", 1)[1]).read_bytes() != z.read(e)], [], "every file of the %s as it was" % kind)
        again = bundle.install(data, replace=True, root=str(root))
        t.eq((again["ok"], again["replaced"]), (True, dest), "and again over itself, when that is asked")
