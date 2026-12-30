# SPDX-License-Identifier: GPL-3.0-or-later
"""What a test ABOUT an installed part needs, said in its skip (the tests rework, 12-24): a bare checkout (dict/ holding
only .gitkeep, no models, no lexicon data, a copy without .git) skips such a test naming the part; where the part is
installed the test runs.  One place for every suite: needs_dictionaries (the units lane's dbf77790, moved here),
needs_writer, needs_lexicon, needs_git, needs_analyzer, needs_sentence_model; and folder(), beside_checkout(), the_writer(): WHERE
a real install is, so that a test which asks one runs wherever the set-up has it, with no variable to remember (a0.8.8:
eleven tests waited for a PARSEH_... that no run ever gave them)."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "lib"))


def folder(kind):
    """The set-up's installed folder `kind` (dict, stt, glossmodel ...) as this process may read it -> str: the
    sandbox's under the runner, the checkout's in a plain run; empty or not there when it is not installed."""
    import sandbox
    return str(sandbox.place(kind))


def beside_checkout(name):
    """`name` beside the repository's own checkout -> str: a worktree or a laid copy stands elsewhere, and what lies
    beside the checkout (the converted translators' folder) is found from the repository they share."""
    r = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=ROOT, capture_output=True,
                       text=True)
    main = os.path.dirname(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else ROOT
    return os.path.join(os.path.dirname(main), name)


def the_writer():
    """(the writing model's file, a Python that has llama.cpp), or None where one of them is not installed."""
    import json
    try:
        with open(os.path.join(folder("glossmodel"), "writing.json"), encoding="utf-8") as fh:
            model = json.load(fh).get("path") or ""
    except (OSError, ValueError):
        model = ""
    model = os.path.join(folder("glossmodel"), model) if model else ""
    python = os.path.join(ROOT, "llm-scoring", "runtime", "bin", "python3")
    return (model, python) if os.path.isfile(model) and os.path.isfile(python) else None


def needs_dictionaries(test, *codes):
    """The installed dictionaries of `codes` (dict/<code>.db)."""
    import lookup
    missing = [c for c in codes if not os.path.exists(lookup.path_for(c))]
    if missing:
        test.skipTest("needs the installed %s dictionar%s (%s)" % (
            ", ".join(missing), "y" if len(missing) == 1 else "ies",
            ", ".join(os.path.relpath(lookup.path_for(c), os.path.dirname(lookup.DICT_DIR)) for c in missing)))


def needs_writer(test, code="fa"):
    """The writing model installed (Settings, the writing model: glossmodel's record and its file)."""
    import glossmodel
    try:
        ok = bool((glossmodel.installed(code) or {}).get("writing"))
    except Exception:           # noqa: BLE001
        ok = False
    if not ok:
        test.skipTest("needs the installed writing model (glossmodel/)")


def needs_lexicon(test, *pairs):
    """The lexicon data of each (code, gloss): lexicon/<code>-<gloss>.db, where the translations and the corpus
    witnesses are kept."""
    import glosslexicon
    missing = [p for p in pairs if not os.path.exists(glosslexicon.path_for(*p))]
    if missing:
        test.skipTest("needs the lexicon data of %s (%s)" % (
            ", ".join("%s-%s" % p for p in missing),
            ", ".join(os.path.relpath(glosslexicon.path_for(*p), ROOT) for p in missing)))


def needs_pack(test, code, gloss, but=None):
    """A real pack of words of a pair (corpus/<code>-<gloss>.words.db), whose sentences weigh a word's meanings: shown to
    THIS test alone, since every other says what is so without one.  Only one tests/packs.json names, from a kept store
    (PARSEH_TEST_STORE); it is only read.  `but`: why the test cannot be asked with the pack there is."""
    from unittest import mock

    import parts
    import wordpack
    name = "%s-%s.words.db" % (code, gloss)
    at = [os.path.join(s, "corpus", name) for s in os.environ.get("PARSEH_TEST_STORE", "").split(os.pathsep) if s]
    at = [p for p in at if os.path.exists(p) and parts.may_have(p)]
    if not at:
        test.skipTest("needs the pack of words %s-%s that tests/packs.json names (corpus/%s of PARSEH_TEST_STORE)" % (code, gloss, name))
    if but:
        test.skipTest(but)
    real = wordpack.path_for
    p = mock.patch.object(wordpack, "path_for", lambda c, g: at[0] if (c, g) == (code, gloss) else real(c, g))
    p.start()
    test.addCleanup(p.stop)


def needs_git(test):
    """A git checkout (a test that lists the sources by git ls-files)."""
    try:
        subprocess.run(["git", "rev-parse", "--git-dir"], cwd=ROOT, check=True, capture_output=True)
    except (OSError, subprocess.CalledProcessError):
        test.skipTest("needs a git checkout (git ls-files lists the sources)")


def needs_analyzer(test, code, syntax=False):
    """An analyzer installed that reads `code` (analysis/, Settings, the analyzers): a test of what the real one does.
    In the bare set-up (tests/setups.py) it skips; a test that needs NO analyzer pins it off for itself instead."""
    try:
        import analyzer
        ok = bool(analyzer.available(code, syntax=syntax) if syntax else analyzer.available(code))
    except Exception:           # noqa: BLE001
        ok = False
    if not ok:
        test.skipTest("needs an installed analyzer that reads %s%s (analysis/)" % (code, " with syntax" if syntax else ""))


def needs_sentence_model(test):
    """The sentence model installed (sentmodel/, Settings, the sentence model): skips in the bare set-up."""
    try:
        import getsentmodel
        ok = bool(getsentmodel.installed())
    except Exception:           # noqa: BLE001
        ok = False
    if not ok:
        test.skipTest("needs the installed sentence model (sentmodel/)")


def needs_installed(test, *kinds):
    """Each installed folder of `kinds` (tests/setups.py INSTALLED: analysis, stt, sentmodel, glossmodel, corpus,
    mt) holds something, where the test reads it (the runner's sandbox shows the set-up's): for a test proved
    only with those installed, not narrowed further.  In the bare set-up it skips and names what is missing."""
    import sandbox
    import setups
    missing = [k for k in kinds if not setups._full(str(sandbox.place(k)))]
    if missing:
        test.skipTest("needs installed: %s (the full set-up)" % ", ".join(missing))

