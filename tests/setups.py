# SPDX-License-Identifier: GPL-3.0-or-later
"""THE TWO SET-UPS A RUN IS MADE IN (a0.8.7, the coordinator's ruling for the final run, 12-25).

    python3 tests/run.py --setup bare ...     in a copy that is a first install
    python3 tests/run.py --setup full ...     in a copy that is the owner's computer

A SET-UP IS A COPY'S OWN INSTALLS (or, with PARSEH_TEST_PARTS set, a parts folder: tests/parts.py).  Every module runs
in a sandbox (tests/sandbox.py) whose dict/, analysis/, sentmodel/ ... are empty, so without --setup no module sees
what the copy has installed.  With it, the runner reads what the copy holds (INSTALLED below: dict/<code>.db,
analysis/, stt/, sentmodel/, glossmodel/, corpus/, mt/), refuses a declaration the copy does not match (exit 2, nothing
run), shows every one of those folders in every module's sandbox at its own place (a link: a test that wrote there
would write into the copy, which is why a set-up is a throwaway copy, never a worktree), writes the set-up and what
it found into the record, and names the set-up on every line it prints.  The final run is made in two such copies.

Every module is green in both.  A test that can only run in one set-up says
so by tests/installed.py's markers (needs_dictionaries, needs_analyzer, needs_sentence_model, ...): it skips in the
other, it never fails there.  A test that needs a part to be ABSENT does not skip: it pins the part off for itself
(test_wordpack's Tree, test_words_transliteration's Tmp), so it holds in both.

    bare   dictionaries (dict:<code>), and no analyzer, no sentence model, no writing model
    full   EVERYTHING Parseh can install (full_dictionaries(), FULL_FOLDERS): every bilingual dictionary of the
           registry with its Arabic varieties and Persian's sound list, every own dictionary (lib/owndict.py
           fetched), and analysis/, stt/, sentmodel/, glossmodel/, corpus/, mt/ -- a copy named full that lacks one is
           refused, with what it lacks (the release run of 12-25 was made in a "full" copy without eleven own
           dictionaries, and nothing said so)
"""
import glob
import os
import shutil
from pathlib import Path

import parts as testparts

HERE = Path(__file__).resolve().parent
# a copy's installed folders -> the kind each is in a set-up (dict/ is read file by file: it holds .gitkeep)
INSTALLED = {"analysis": "analysis", "stt": "stt", "sentmodel": "sentmodel", "glossmodel": "glossmodel",
             "corpus": "corpus", "mt": "mt"}


def _full(d):
    return os.path.isdir(d) and any(n != ".gitkeep" for n in os.listdir(d))


# the bare set-up's twenty dictionaries: the copies kept since 2026-12-22 (docs/releasing.md, step 1)
BARE_DICTIONARIES = ("ar", "ar.egy", "ar.gulf", "ar.lev", "ar.mor", "ca", "de", "en", "es", "fa", "fa.own.wiktionary",
                     "fa.sounds.kaamel", "fr", "hi", "it", "it.own.wiktionary", "ja", "tr", "tr.own.wiktionary", "zh")

# what the full set-up holds besides its dictionaries: every installed folder
FULL_FOLDERS = ("analysis", "stt", "sentmodel", "glossmodel", "corpus", "mt")


def full_dictionaries():
    """dict/<name>.db the full set-up holds -> [name], from the product's own registry (lib/languages.json read by
    lib/languages.py, and lib/owndict.py): each language's bilingual dictionary, its varieties' (ar.egy ...), its
    sound lists' (fa.sounds.kaamel) and every own dictionary it can fetch (fa.own.wiktionary, tr.own.kenet ...)."""
    import paths                       # lib/ on the path, as for every test (tests/paths.py)
    paths.put()
    import languages
    import owndict
    out = []
    for code, L in sorted(languages.LANGS.items()):
        out.append(code)
        out += ["%s.%s" % (code, v["key"]) for v in (getattr(L, "varieties", None) or [])]
        out += ["%s.sounds.%s" % (code, x["key"]) for x in (getattr(L, "sound_lists", None) or [])]
        out += ["%s.own.%s" % (code, x["key"]) for x in owndict.fetched(code)]
    return out


# "A WRITER THAT MAY WRITE", in the product's own words, asked of the copy in the copy's own code: the writing
# model's record earns "write" or "write_alone" for some language (glossmodel.earned_jobs, which also wants the model
# file the record names) and the llama.cpp runtime is there to run it (glossmodelwrite.runtime_python:
# llm-scoring/runtime).  A glossmodel/ folder alone is not it: the converb red of the release run came from fin-B's
# writer, with earned writing, which a copy holding only the sentence model does not have.
_WRITER_CODE = """
import json, sys
sys.path[:0] = ["lib", "."]
import glossmodel, glossmodelwrite, languages
rec = glossmodel.writing_record()
jobs = {c: [j for j in glossmodel.earned_jobs(c, None, rec) if j in ("write", "write_alone")]
        for c in sorted(languages.LANGS)} if rec else {}
print(json.dumps({"record": bool(rec), "model": (rec or {}).get("name"),
                  "jobs": {c: j for c, j in jobs.items() if j},
                  "runtime": bool(glossmodelwrite.runtime_python())}))
"""


def writer(checkout):
    """What the copy's own code says of its writing model -> {"record", "model", "jobs": {code: [job]}, "runtime"},
    or {"error": why}."""
    import json
    import subprocess
    import sys
    env = {k: v for k, v in os.environ.items() if k not in ("PARSEH_SANDBOX", "PARSEH_SANDBOX_TRACKED", "PYTHONPATH")}
    r = subprocess.run([sys.executable, "-c", _WRITER_CODE], cwd=str(checkout), env=env, capture_output=True,
                       text=True, timeout=120)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        return {"error": (r.stderr.strip().splitlines() or ["no answer"])[-1]}


def probe_checkout(checkout):
    """What a copy has installed, in the same shape as a parts folder's probe."""
    root = Path(checkout)
    kinds = {}
    dicts = sorted(os.path.basename(p)[:-3] for p in glob.glob(str(root / "dict" / "*.db")))
    if dicts:
        kinds["dict"] = dicts
    for folder, kind in INSTALLED.items():
        if _full(root / folder):
            kinds[kind] = sorted(n for n in os.listdir(root / folder) if n != ".gitkeep")
    return {"folder": str(root), "parts": ["%s:%s" % (k, w) for k, ws in sorted(kinds.items()) for w in ws],
            "kinds": kinds, "from": "the copy's own installs"}

SETUPS = {
    "bare": "dictionaries, and no analyzer, no sentence model, no writing model (a first install)",
    "full": "dictionaries, the analyzer, the sentence model and a translator (the owner's computer)",
}


def probe(folder=None, checkout=None):
    """What the set-up holds: the parts folder where PARSEH_TEST_PARTS (or `folder`) names one, else the copy's own
    installs (`checkout`).  The parts folder"""
    if testparts.folder_of(folder) is None and checkout is not None:
        return probe_checkout(checkout)
    return _probe_parts(folder)


def _probe_parts(folder=None):
    """What the parts folder holds -> {"folder": str, "parts": [names], "kinds": {kind: [what, ...]}}, or
    {"error": why} where there is no folder to read."""
    f = testparts.folder_of(folder)
    if f is None:
        return {"error": "PARSEH_TEST_PARTS is not set: under the runner a set-up is a parts folder (tests/parts.py)"}
    try:
        have = testparts.manifest(f)["parts"]
    except (OSError, ValueError, KeyError) as e:
        return {"error": "no manifest readable in %s: %s" % (f, e)}
    kinds = {}
    for name in sorted(have):
        kind, _sep, what = name.partition(":")
        kinds.setdefault(kind, []).append(what)
    return {"folder": str(f), "parts": sorted(have), "kinds": kinds}


def problems(name, got):
    """Why the folder is not the set-up `name` declares -> [] where it is."""
    if "error" in got:
        return [got["error"]]
    k = got.get("kinds") or {}
    said = ["corpus/%s is not a pack tests/packs.json names, and no test may have it: lay the copy again (tests/laysetup.py)" % w
            for w in k.get("corpus") or [] if got.get("folder") and not testparts.may_have(Path(got["folder"]) / "corpus" / w)]
    if not k.get("dict"):
        said.append("no dictionary part (dict:<code>): both set-ups have them")
    if name == "bare":
        for kind, what in (("analysis", "the analyzer"), ("sentmodel", "the sentence model"),
                           ("glossmodel", "the writing model")):
            if k.get(kind):
                said.append("%s is in it (%s): a bare set-up has none" % (
                    what, ", ".join("%s:%s" % (kind, w) for w in k[kind])))
    elif name == "full":
        for kind, what in (("analysis", "the analyzer"), ("sentmodel", "the sentence model"), ("mt", "a translator")):
            if not k.get(kind):
                said.append("%s is not in it (%s:<what>): a full set-up has it" % (what, kind))
        if "folder" in got and got.get("from") == "the copy's own installs":
            for kind in FULL_FOLDERS:
                if kind not in ("analysis", "sentmodel", "mt") and not k.get(kind):
                    said.append("%s/ is empty or missing: a full set-up has it" % kind)
            w = writer(got["folder"])
            if "error" in w:
                said.append("the writing model could not be asked: %s" % w["error"])
            else:
                if not w["jobs"]:
                    said.append("no writer that may write: the writing model's record earns no write job (%s): a "
                                "full set-up has one" % (w["model"] or "no record"))
                if not w["runtime"]:
                    said.append("the llama.cpp runtime is not installed (llm-scoring/runtime): the writer cannot run")
            lacks = [d for d in full_dictionaries() if d not in (k.get("dict") or [])]
            if lacks:
                said.append("dict/ lacks %d of what Parseh can install: %s (a full set-up has every one)"
                            % (len(lacks), ", ".join(lacks)))
    else:
        said.append("no set-up is called %r (%s)" % (name, ", ".join(sorted(SETUPS))))
    return said


def say(got):
    """One line of what the folder holds."""
    if "error" in got:
        return got["error"]
    return "%s: %s" % (got["folder"], "; ".join("%s %s" % (kind, ", ".join(w)) for kind, w in sorted(got["kinds"].items())))


def show(sandbox_root, folder=None, checkout=None):
    """Every part of the set-up shown in a module's sandbox at its own place (a link, as parts.need does) -> the
    number of units shown: the parts folder's units, or the copy's installed folders."""
    f = testparts.folder_of(folder)
    if f is None and checkout is not None:
        root, n = Path(checkout), 0
        units = [os.path.relpath(p, root) for p in glob.glob(str(root / "dict" / "*.db"))]
        units += [d for d in INSTALLED if _full(root / d)]
        for rel in units:
            at = Path(sandbox_root) / rel
            at.parent.mkdir(parents=True, exist_ok=True)
            if at.is_symlink() or at.is_file():
                at.unlink()
            elif at.is_dir():
                shutil.rmtree(at)
            at.symlink_to(os.path.realpath(root / rel), target_is_directory=(root / rel).is_dir())
            n += 1
        return n
    have = testparts.manifest(f)["parts"]
    n = 0
    for name in sorted(have):
        for rel in sorted(have[name]["files"]):
            at = Path(sandbox_root) / rel
            at.parent.mkdir(parents=True, exist_ok=True)
            if at.is_symlink() or at.is_file():
                at.unlink()
            elif at.is_dir():
                shutil.rmtree(at)
            src = f / rel
            at.symlink_to(src, target_is_directory=src.is_dir())
            n += 1
    return n
