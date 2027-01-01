# SPDX-License-Identifier: GPL-3.0-or-later
"""THE INSTALLED PARTS, LAID BY ONE COMMAND ON ANY COMPUTER (a0.8.9).

    python3 tests/laystore.py FOLDER                   what the whole check asks for: PARSEH_TEST_STORE=FOLDER then names it
    python3 tests/laystore.py FOLDER --everything      all that tests/smallparts.py needs to cut the small parts again
    python3 tests/laystore.py FOLDER --list            what is there and what is not, and nothing is fetched

THIS COMMAND FETCHES; A TEST NEVER DOES.  Nearly every test needs nothing installed (tests/smallparts.py).  What is
fetched is the browser the tests are made for (tests/chromium.py), and for the few that ask the real programs themselves whether
they still start and answer: a translator in the browser, the published files of OPUS-MT, the Arabic analyzer, a writing model.
Without these four, those few tests are said, NOT RUN HERE, and the check is green.

FOLDER becomes a Parseh of its own: this checkout's program, copied, and the parts put into it by ITS OWN installers, the ones
the Settings pages press, each from its public source and each file checked against the sum Parseh pins where it pins one.  Asked
again it goes on from where it was: a part that is there is not fetched again.  FOLDER/laid.json says of each part what it is made of: its
files, their bytes and their SHA-256, and the day.

WHEN A SOURCE CHANGES.  A pinned file that is no longer the same is refused by its installer, and said here.  A source with no
pin (Mozilla's list of models, a dictionary made from the newest Wiktionary) may give something newer: the tests that use these ask
whether Parseh can use it, never what exactly it says, so a newer one is not a red.
"""
import argparse
import datetime
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOT_THE_PROGRAM = ("tests/", "docs/", "html-guide/", "books/", "clips/", "TODOs/", "extensions/", ".github/")
RECORD = "laid.json"

WRITER = """
import json, os, sys
import download, glossmodelwrite, glossmodelwriteget, llamaruntime, project, version
if not llamaruntime.here():
    llamaruntime.build(lambda line, done=None, total=None: print("  " + line, flush=True) if done is None else None)
pin, to = glossmodelwrite.SIZES[sys.argv[1]], glossmodelwriteget._path_of(sys.argv[1])
os.makedirs(os.path.dirname(to), exist_ok=True)
if not (os.path.isfile(to) and os.path.getsize(to) == pin["size"]):
    print("  %(name)s, %(size)d bytes, %(repo)s" % pin, flush=True)
    download.fetch(glossmodelwriteget.URL % pin, to, sha256=pin["sha256"], size=pin["size"], limit=pin["size"] + 1, headers={"User-Agent": project.agent(version.VERSION)})
json.dump({"name": pin["name"], "size": sys.argv[1], "path": os.path.abspath(to), "earned": {}}, open(os.path.join("glossmodel", "writing.json"), "w"))
"""


def call(module, what):
    """A program of one line for an installer that has no command of its own."""
    return ["-c", "import %s as m; m.%s" % (module, what)]


def parts(everything=False):
    """[(name, what is looked for in FOLDER, the installer's command, what is it for)]."""
    out = [
        ("the tests' browser", "chromium/chrome-*", [str(Path(__file__).with_name("chromium.py")), "chromium"]),
        ("the browser's translation program", "mt/engine", ["lib/getmt.py", "--engine"]),
        ("Mozilla's Italian to English", "mt/it-en/meta.json", ["lib/getmt.py", "it", "en"]),
        ("Mozilla's Persian to English", "mt/fa-en/meta.json", ["lib/getmt.py", "fa", "en"]),
        ("OPUS-MT's English to Italian", "mt/opusmt/opus-mt-deu_eng_fra_por_spa-itc/meta.json", ["lib/getopusmt.py", "en", "it"]),
        ("the Arabic analyzer", "analysis/runtime/lib/python*/site-packages/farahidi-*.dist-info/RECORD", ["lib/getanalysis.py", "get", "farahidi"]),
        ("a writing model and its program", "glossmodel/writing.json", ["-c", WRITER, "large" if everything else "small"]),
    ]
    if not everything:
        return out
    # every dictionary by its own name: one of the language's in English, one in the language itself, a list of sounds
    import setups
    small = Path(__file__).parent / "small"
    for name in setups.full_dictionaries():
        code, _, own = name.partition(".")
        kind, _, key = own.partition(".")
        ask = ["lib/owndict.py", "%s.%s" % (code, key)] if kind == "own" else call("soundlist", "build('%s.%s')" % (code, key)) if kind == "sounds" else call("getdict", "build('%s')" % name)
        out.append(("dictionary " + name, "dict/%s.db" % name, ask))
    for f in sorted((small / "corpus").glob("*.jsonl.xz")):
        a, b = f.name[:-len(".jsonl.xz")].split("-")
        out.append(("sentences %s-%s" % (a, b), "corpus/%s-%s.db" % (a, b), call("getcorpus", "build('%s', '%s', collections=[])" % (a, b))))
    out += [("how common a word is, " + c, "corpus/%s.freq.txt" % c, ["lib/getfreq.py", c]) for c in ("en", "fa", "ja", "tr")]
    out += [("quickmt's %s to %s" % (a, b), "mt/quickmt/%s-%s/meta.json" % (a, b), call("getquickmt", "build('%s', '%s')" % (a, b))) for a, b in (("fa", "en"), ("it", "en"), ("tr", "en"))]
    out += [
        ("Mozilla's English to Italian", "mt/en-it/meta.json", ["lib/getmt.py", "en", "it"]),
        ("NLLB-200", "mt/nllb/meta.json", call("getnllb", "build('fa', 'en')")),
        ("WordNet's synonyms", "mt/synonyms.en.json", ["lib/getsyn.py"]),
        ("the sentence model of the glosses", "glossmodel/sentence", call("glossmodelsent", "build()")),
        ("LaBSE and its program", "sentmodel", ["lib/getsentmodel.py", "get"]),
        ("every analyzer", "analysis/models/LICENSE-MODELS.txt", call("getanalysis", "build(['udpipe:' + c for c in m.pins.UDPIPE_MODELS] + ['starlang', 'rawi'])")),
        ("the speech model", "stt/models/large-v3", ["lib/getstt.py", "get", "large-v3"]),
    ]
    return out


def there(folder, looked_for):
    return [p for p in folder.glob(looked_for) if not p.is_dir() or any(x.name != ".gitkeep" for x in p.iterdir())]


def program(folder):
    """This checkout's program in FOLDER, as it stands: every file git tracks but for the tests, the documents and the shelves."""
    names = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\0")
    for n in names:
        if n and not n.startswith(NOT_THE_PROGRAM) and (ROOT / n).is_file():
            to = folder / n
            text = (ROOT / n).read_bytes()
            if not to.is_file() or to.read_bytes() != text:
                to.parent.mkdir(parents=True, exist_ok=True)
                to.write_bytes(text)


def made_of(folder, was):
    """{file: [bytes, sha256]} of what an installer put there: what was not there before, but for a program's own packages."""
    out = {}
    for d in ("chromium", "dict", "corpus", "mt", "analysis", "stt", "sentmodel", "glossmodel", "llm-scoring"):
        for here, folders, files in os.walk(folder / d):
            folders[:] = [f for f in folders if f not in ("__pycache__", "site-packages", "tmp", "bin", "include")]
            for f in files:
                p = Path(here) / f
                rel = p.relative_to(folder).as_posix()
                if f != ".gitkeep" and rel not in was and not p.is_symlink():
                    h = hashlib.sha256()
                    with open(p, "rb") as fh:
                        for block in iter(lambda: fh.read(1 << 20), b""):
                            h.update(block)
                    out[rel] = [p.stat().st_size, h.hexdigest()]
    return out


def lay(folder, everything=False, say=print):
    """-> the names of the parts that could not be had."""
    folder = Path(folder).resolve()
    if folder == ROOT or ROOT in folder.parents or (folder.is_dir() and any(folder.iterdir()) and not (folder / RECORD).is_file()):
        raise SystemExit("%s is not a folder this command may fill: name a new one, outside the checkout" % folder)
    folder.mkdir(parents=True, exist_ok=True)
    at = folder / RECORD
    record = json.loads(at.read_text(encoding="utf-8")) if at.is_file() else {}
    at.write_text(json.dumps(record), encoding="utf-8")
    program(folder)
    env = dict(os.environ, PYTHONPATH=str(folder / "lib"), PIP_NO_CACHE_DIR="1", PYTHONNOUSERSITE="1")
    # (the compiled files beside their sources, whatever this shell says: else a test's first use would write them there)
    for name in ("PYTHONPYCACHEPREFIX", "PYTHONDONTWRITEBYTECODE"):
        env.pop(name, None)
    failed = []
    for name, looked_for, ask in parts(everything):
        if name in record and there(folder, looked_for):
            say("here      " + name)
            continue
        say("fetching  " + name)
        was = {f for x in record.values() for f in x["files"]}
        r = subprocess.run([sys.executable, *ask], cwd=folder, env=env)         # (its words go where this command's go)
        if r.returncode or not there(folder, looked_for):
            say("NOT HAD   %s (its installer ended with %s)" % (name, r.returncode))
            failed.append(name)
            continue
        got = made_of(folder, was)
        record[name] = {"day": datetime.date.today().isoformat(), "bytes": sum(b for b, _ in got.values()), "files": got}
        at.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
        say("laid      %s, %.1f MB in %d files" % (name, record[name]["bytes"] / 1e6, len(got)))
    return failed


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0], epilog="The rest: the head of this file.")
    ap.add_argument("folder")
    ap.add_argument("--everything", action="store_true", help="all that cutting the small parts again needs, not only what the check asks for")
    ap.add_argument("--list", action="store_true", help="say what is there and what is not; fetch nothing")
    a = ap.parse_args()
    if a.list:
        for name, looked_for, _ask in parts(a.everything):
            print("%-10s%s" % ("here" if there(Path(a.folder), looked_for) else "not here", name))
        return 0
    failed = lay(a.folder, a.everything)
    if failed:
        print("not had: %s. Asked again, the command goes on from here." % ", ".join(failed))
        return 1
    print("all of it is there:\n    export PARSEH_TEST_STORE=%s" % Path(a.folder).resolve())
    return 0


if __name__ == "__main__":
    sys.exit(main())
