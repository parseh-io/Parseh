# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT PARSEH NEEDS AND HOW IT IS INSTALLED (lib/runtime.py, serve.bat's first run in lib/launcher.py): one list, one order of
looking, and what an installer says as it goes (docs/installer.md).  The shell scripts themselves: journey/install-scripts.mjs."""
import io
import json
import os
import re
import stat
import sys
from unittest import mock

from fn import ROOT, test

READ = lambda rel: (ROOT / rel).read_text(encoding="utf-8")


def python(at):
    """An environment that has a python, as a file."""
    import runtime
    p = runtime.python_in(str(at))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w").close()
    os.chmod(p, 0o755)
    return str(at), p


def heard(do):
    """What an installer's window is told while `do(report)` runs."""
    import runtime
    out = io.StringIO()
    got = do(runtime.Report(True, out))
    return got, [json.loads(x) for x in out.getvalue().splitlines()]


@test("one list of what Parseh needs")
def _(t):
    import runtime
    import segmenter
    spec, names = runtime.env_spec(), {n.lower() for _m, n, _w in runtime.PACKAGES}
    t.eq({n.lower() for n, _s in spec["pip"]}, names, "environment.yml and the list have the same packages")
    t.eq({n for n, _s in spec["conda"]} - {"python", "pip"}, {n for _p, n, _w in runtime.ENV_TOOLS}, "and the same programs")
    t.ok(("python", "python=3.12") in spec["conda"], "the Python is said", spec["conda"])
    t.ok(("pyarrow", "pyarrow>=26.0.1") in spec["pip"], "the reader of Parquet files is on it", spec["pip"])
    t.eq([(c, m) for c, b in segmenter.BACKENDS.items() for m in b["modules"] if m not in {m for m, _n, _w in runtime.PACKAGES}], [], "so is what divides a language into words")
    e = t.tmp / "e.yml"
    e.write_text("name: x\nchannels:\n  - conda-forge\ndependencies:\n  - python=3.12   # a comment\n  - pip:\n      - A>=1\n      # a note\n      - b-c\n  - deno\n")
    t.eq(runtime.env_spec(str(e)), {"conda": [("python", "python=3.12"), ("deno", "deno")], "pip": [("A", "A>=1"), ("b-c", "b-c")]}, "the file is read as conda reads it")


@test("where the environment is looked for")
def _(t):
    import runtime
    conda, env = python(t.tmp / "conda/envs" / runtime.ENVNAME), {k: v for k, v in os.environ.items() if k != "PARSEH_PYTHON"}
    with mock.patch.object(runtime, "LOCAL_ENV", str(t.tmp / "own")), mock.patch.object(runtime, "conda_roots", lambda: [str(t.tmp / "conda")]), mock.patch.dict(os.environ, env, clear=True):
        t.eq(runtime.find_env(), conda, "conda's")
        own = python(t.tmp / "own")
        t.eq(runtime.find_env(), own, "Parseh's own folder before it")
        os.environ["PARSEH_PYTHON"] = conda[1]
        t.eq(runtime.find_env()[1], conda[1], "and the one a person names before all")
    for plat, machine, win, want in (("linux", "x86_64", False, "linux-64"), ("linux", "aarch64", False, "linux-aarch64"), ("darwin", "arm64", False, "osx-arm64"), ("darwin", "x86_64", False, "osx-64"), ("win32", "AMD64", True, "win-64")):
        with mock.patch.object(runtime.sys, "platform", plat), mock.patch.object(runtime.platform, "machine", lambda m=machine: m), mock.patch.object(runtime, "WIN", win):
            t.eq(runtime.micromamba_platform(), want, "what is fetched where there is none: " + want)


@test("what an install says as it goes")
def _(t):
    import runtime
    out = io.StringIO()
    with mock.patch("sys.stdout", out):
        code = runtime.main(["install", "--json", "--dry-run"])
    said, doc = [json.loads(x) for x in out.getvalue().splitlines()], READ("docs/installer.md")
    t.eq((code, [e["id"] for e in said if e["event"] == "step"]), (0, ["env", "packages", "guide", "models", "readers"]), "its five steps, in order")
    t.eq((said[-1]["event"], said[-1]["ok"]), ("done", True), "and its end")
    t.eq([x for x in ('"event": "step"', '"event": "log"', '"event": "done"', "--dry-run", "`warning`", "**guide**") if x not in doc], [], "as docs/installer.md has it")

    def offline(_r):
        raise OSError("offline")
    with mock.patch.object(runtime, "find_env", lambda: (None, None)), mock.patch.object(runtime, "get_micromamba", offline):
        got, said = heard(runtime.install)
    t.eq((got, said), (False, [{"event": "step", "id": "env", "title": "the environment", "state": "failed", "detail": "could not download micromamba: offline"}, {"event": "done", "ok": False}]), "a step that fails is said, and ends it")
    for rc, state in ((0, "done"), (1, "warning")):
        ran = []
        with mock.patch.object(runtime, "run", lambda cmd, *_a, **_k: ran.append(cmd) or rc):
            got, said = heard(lambda r: runtime.build_guide("/env/bin/python3", None, r))
        t.eq((got, ran, [(e["id"], e["state"]) for e in said]), (True, [["/env/bin/python3", str(ROOT / "html-guide/build.py")]], [("guide", "running"), ("guide", state)]), "the guide's compile, and it stops nothing: " + state)


@test("an older environment gets only what it lacks")
def _(t):
    import runtime
    have, ran = {m: True for m, _n, _w in runtime.PACKAGES}, []
    have["zstandard"] = False

    def run(cmd, *_a, **_k):
        ran.append(cmd)
        have["zstandard"] = True
        return 0
    with mock.patch.object(runtime, "modules", lambda _py: dict(have)), mock.patch.object(runtime, "tool", lambda name, *_a, **_k: "/env/bin/" + name), mock.patch.object(runtime, "run", run):
        t.eq(heard(lambda r: runtime.complete_env("/env", "/env/bin/python3", r))[0], True, "it is complete")
        t.eq(ran, [["/env/bin/python3", "-m", "pip", "install", "zstandard>=0.22"]], "by one package")
        t.eq(([e["state"] for e in heard(lambda r: runtime.complete_env("/env", "/env/bin/python3", r))[1]], len(ran)), (["done"], 1), "and then by none")


@test("Windows' first run")
def _(t):
    import guidebuild
    import launcher

    def first_run(guide, packages=()):
        ran, out = [], io.StringIO()
        stands = [(launcher, "interactive", lambda: False), (launcher, "MARKER", str(t.tmp / "done")), (launcher, "bundled_web_fonts", lambda: []), (launcher, "cjk_content", lambda: []),
                  (launcher, "find_openssl", lambda: "/usr/bin/openssl"), (launcher, "find_tailscale", lambda: None), (launcher, "all_books", lambda: []), (launcher, "build_readers", lambda: True),
                  (launcher, "have_cert", lambda: True), (launcher, "run_tool", lambda args, cwd=None: ran.append(args) or True), (launcher.runtime, "find_env", lambda: ("/env", sys.executable)),
                  (launcher.runtime, "status", lambda: {"packages": list(packages), "models": [], "missing": []}), (launcher.runtime, "install", lambda *_a, **_k: ran.append("install")),
                  (guidebuild, "status", lambda guide=None: guide_state), (sys, "stdout", out)]
        guide_state, on = guide, [mock.patch.object(*s) for s in stands]
        for p in on:
            p.start()
        try:
            launcher.wizard()
        finally:
            for p in reversed(on):
                p.stop()
        return ran, out.getvalue()
    ran, said = first_run({"built": False, "stale": None}, [{"have": False, "name": "a-package", "what": "what it is for"}])
    t.eq(ran, [[str(ROOT / "html-guide/build.py")]], "with everything installed it still compiles the guide")
    t.has(said, "ok    the guide compiled", "and says so")
    t.has(said, re.compile("--? +a-package -- what it is for"), "what is missing is named from the one list")
    ran, said = first_run({"built": True, "stale": False})
    t.eq(ran, [], "a guide made from these very pages is left alone")
    t.has(said, "ok    the guide, already compiled from these pages", "and that is said")


@test("every way to start looks in the same places")
def _(t):
    for f in ("serve.sh", "build.sh", "install.sh", "Parseh.command"):
        t.has(READ(f), "lib/env.sh", "through lib/env.sh: " + f)
    for f in ("serve.bat", "install.bat"):
        t.has(READ(f), ".runtime\\env\\python.exe", "Parseh's own environment: " + f)
    t.ok((ROOT / "Parseh.command").stat().st_mode & stat.S_IXUSR, "the Mac's can be double-clicked")
