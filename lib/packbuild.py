#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The steps of a ready-made practice pack, one at a time, for the packs' repository.

    python3 lib/packbuild.py pairs                        the pairs ready-made packs are built for
    python3 lib/packbuild.py environment                  make this Parseh's own environment, in .runtime/
    python3 lib/packbuild.py needs <code> <gloss>         what the pair is built from, what is here, what it costs
    python3 lib/packbuild.py get <code> <gloss> <piece>   fetch one piece
    python3 lib/packbuild.py build <code> <gloss>         build the pack, in corpus/
    python3 lib/packbuild.py split <code> <gloss> <folder> the published files, the guard, the sizes, the figures
    python3 lib/packbuild.py try <folder> <pair>          the published files tried
    python3 lib/packbuild.py guard <folder> [pair]        what stops a folder from being published

`pack.py`, the one file of the packs' repository, runs these and nothing else of Parseh: it keeps the order, the record,
the report and the publishing, and holds no line of Parseh's own code.  So WHAT THIS PRINTS IS A CONTRACT (docs/words.md
"Ready-made packs"): JSON objects, one a line, on the standard output --

    {"event": "say", "line"}                    something to write in the log
    {"event": "progress", "done", "total"}      how far the step is
    {"event": "result", ...}                    the answer, the last line but one
    {"event": "stop", "why"}                    what stops the step, in a sentence; the exit status is then 1
    {"event": "used", "mb"}                     the most memory the step took, where the system says (the last line)

-- and everything else any module prints goes to the standard error.

THE TREE IT RUNS IN IS pack.py's OWN, made for this and holding nobody's books, videos, words or settings: `needs` and
`build` look, and refuse where there are any.  It is never run in a person's Parseh.  Only `environment`, `pairs` and
`needs` run before the environment exists, so nothing but the standard library is imported at the top.
"""
import contextlib
import hashlib
import json
import os
import shutil
import signal
import sys
import time

LIB = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(LIB)
if LIB not in sys.path:
    sys.path.insert(0, LIB)

CONTRACT = 1                    # raised when pack.py of today could not read what this prints
# THE PAIRS: every language to English and English to every language, worked out from the registry, and the one variety
# the owner named (2026-12-04): the others have too few sentences.  It is taught, never taught IN: no en-ar.egy
VARIETIES = (("ar.egy", "en"),)
# where a person's own things would be: a tree with one of them is somebody's Parseh, or has been used as one
PERSONAL = ("books", "youtube/videos", "youtube/anki", "markdown/library", "exercises", "clips", "words", "texts", "config")
NOBODYS = (".gitkeep", "README.md", ".gitignore")
MODEL_MB = 4000                 # memory to have free for a build with the sentence model (measured: 3.2 GB at the most)
PLAIN_MB = 2000                 # and without it
# what of a tree holds what was fetched: pack.py takes it along when it puts another Parseh in its place
KEEPS = ("corpus", "corpus-aside", "dict", "dict-aside", "arasaac", "mt", "analysis", "sentmodel", ".runtime")
ENVIRONMENT = {"download": 900_000_000, "kept": 1_500_000_000}     # (measured: 1.33 GB kept)
PACK_ROOM = 1_500_000_000       # what the build, the published files and their compressed copies take
# the files of lib/ whose change makes a piece another thing: a piece made by other ones is fetched again
RECIPES = {"dictionary": ("getdict.py", "languages.json"),
           "sentences": ("getcorpus.py", "corpus.py", "outside", "languages.json"),
           "frequency": ("getfreq.py",), "pictograms": ("getarasaac.py",), "wordnet": ("getsyn.py",),
           "cutter": ("segmenter.py",),
           "analyzer": ("analysispins.py", "analyzerworker.py"), "model": ("sentmodelpins.py", "sentmodelworker.py")}


class Stop(Exception):
    """What stops the step, in a sentence for the person at the keyboard."""


_OUT = None


def _emit(event, **more):
    (_OUT or sys.stdout).write(json.dumps(dict({"event": event}, **more), ensure_ascii=False) + "\n")
    (_OUT or sys.stdout).flush()


def say(line="", *_a, **_k):
    if str(line).strip():
        _emit("say", line=str(line).rstrip()[:500])


class _Progress:
    """Every getter's progress(done, total, phase), a line a second at most."""

    def __init__(self):
        self.at = 0.0

    def __call__(self, done, total=None, phase=None):
        now = time.monotonic()
        if now - self.at >= 1 or (total and done >= total):
            self.at = now
            _emit("progress", done=done, total=total, phase=phase or "")


# ---------------------------------------------------------------- the pairs

def pairs():
    """[(code, gloss)] of the packs there may be."""
    import languages
    codes = [c for c in languages.LANGS if c != "en"]
    return [(c, "en") for c in codes] + [("en", c) for c in codes] + [
        p for p in VARIETIES if languages.get(p[0]) is not None]


def name_of(code, gloss):
    import languages
    return "%s to %s" % (named(code), languages.get(gloss).name)


def named(key):
    """A language's name, or its variety's: ar -> Arabic, ar.egy -> Egyptian Arabic."""
    import languages
    L = languages.get(key)
    return L.variety_name_of(key.partition(".")[2]) or L.name


def checked(code, gloss):
    if (code, gloss) not in pairs():
        raise Stop("No ready-made pack is made for %s %s. The pairs are: %s." % (
            code, gloss, ", ".join("%s %s" % p for p in pairs())))
    return code, gloss


def personal():
    """The files of a person's found in this tree, as paths from its top ([] in a tree made for building packs)."""
    found = []
    for top in PERSONAL:
        for folder, _dirs, names in os.walk(os.path.join(ROOT, *top.split("/"))):
            found += [os.path.relpath(os.path.join(folder, n), ROOT) for n in names if n not in NOBODYS]
    return sorted(found)


def nobodys_tree():
    found = personal()
    if found:
        raise Stop("This Parseh holds something of a person's (%s%s). A ready-made pack is built only where there are no "
                   "books, videos, words or settings." % (", ".join(found[:3]), " and %d more" % (len(found) - 3)
                                                           if len(found) > 3 else ""))


# ---------------------------------------------------------------- the environment

def environment():
    """This Parseh's own environment, by its own installer, in .runtime/ and nowhere else: an environment of this name
    the person has elsewhere is neither used nor added to."""
    import runtime
    if os.environ.get("PARSEH_PYTHON"):
        raise Stop("PARSEH_PYTHON is set: the packs are built with an environment of their own.")
    runtime.conda_roots = lambda: []

    class Report(runtime.Report):
        def _emit(self, obj, _text):
            if obj.get("event") == "log":
                say(obj.get("line"))
            elif obj.get("event") == "step":
                say("%s: %s %s" % (obj.get("title"), obj.get("state"), obj.get("detail") or ""))
    report = Report(True)
    prefix, python = runtime.find_env()
    if not prefix:
        prefix, python = runtime.make_env(report)
    if not prefix:
        raise Stop("The environment could not be made. The last lines of the log say why.")
    if not runtime.complete_env(prefix, python, report):
        raise Stop("The environment lacks some packages. The last lines of the log say which.")
    return {"python": python}


def environment_python():
    import runtime
    p = runtime.python_in(runtime.LOCAL_ENV)
    return p if os.path.isfile(p) else None


# ---------------------------------------------------------------- what a pack is built from

def _recipe(kind):
    h = hashlib.sha256()
    for name in RECIPES[kind]:
        top = os.path.join(LIB, name)
        files = [top] if os.path.isfile(top) else sorted(
            os.path.join(d, f) for d, _s, fs in os.walk(top) for f in fs if f.endswith((".py", ".json", ".gz")))
        for p in files:
            with open(p, "rb") as f:
                h.update(hashlib.sha256(f.read()).digest())
    return h.hexdigest()[:16]


def _analyzers(code):
    """The analyzers this Parseh reads the language with that are fetched: [(name, item of lib/getanalysis.py)]."""
    import analyzer
    import analysispins
    out = []
    for name in dict.fromkeys(x for x in (analyzer.MORPHOLOGY.get(code), analyzer.SYNTAX.get(code)) if x):
        if name == "udpipe" and code in analysispins.UDPIPE_MODELS:
            out.append((name, "udpipe:%s" % code))
        elif name in ("farahidi", "starlang"):
            out.append((name, name))
    return out


def wants_list(code, gloss):
    """Does this pair's pack rank its words by a frequency list (lib/getfreq.py: a pair of few sentences)?  None before
    its sentences are here to say."""
    import corpus
    import getfreq
    import languages
    if not getfreq.has_list(code) or languages.get_or_default(code).code in getfreq.CUT_APART:
        return False
    if not os.path.isfile(corpus.path_for(code, gloss)):
        return None
    return bool(getfreq.thin(code, gloss))


def _pieces(code, gloss, without=()):
    """[{"id", "kind", "title", "files", "here", "plan", "get", "licence", "maybe"?}] in the order they are got."""
    import corpus
    import download
    import getanalysis
    import getarasaac
    import getcorpus
    import getdict
    import getfreq
    import getsentmodel
    import getsyn
    import getwords
    import analysispins
    import languages
    import lookup
    import segmenter
    import sentmodelpins
    L, G = languages.get_or_default(code), languages.get_or_default(gloss)
    out = []

    def add(pid, kind, title, files, here, plan, get, licence, **more):
        out.append(dict({"id": pid, "kind": kind, "title": title, "files": files, "here": bool(here), "plan": plan,
                         "get": get, "licence": licence}, **more))
    # the dictionaries first: the sentences of a language written without spaces are cut into words by its dictionary, and
    # refused without it (getcorpus.build)
    # a variety has its own dictionary and its language's (lib/lookup.py _with_variety)
    for key in dict.fromkeys((L.key, L.code, G.code)):
        p_ = lookup.path_for(key)
        add("dictionary:%s" % key, "dictionary", "the dictionary of %s" % named(key), [p_],
            os.path.isfile(p_), lambda key=key: getdict.plan(key),
            lambda p, key=key: getdict.build(key, say=say, progress=p), "CC BY-SA 4.0")
    # and the models the program that cuts them asks for, which it would else look for in the middle of the work: without
    # them every sentence is cut by the dictionary alone, and nothing says so (lookup._cutter_words)
    for key in dict.fromkeys((L.code, G.code)):
        if key in getwords.languages():
            add("cutter:%s" % key, "cutter", "what divides %s into words" % languages.get_or_default(key).name,
                [m["path"] + ".zip" for m in segmenter.models(key)], all(m["have"] for m in segmenter.models(key)),
                lambda key=key: getwords.plan(key), lambda p, key=key: getwords.build(key, say=say, progress=p),
                "MIT (spacy-pkuseg); its part-of-speech model names none")
    path = corpus.path_for(code, gloss)
    add("sentences:%s-%s" % (L.key, G.code), "sentences", "the sentences", [path], os.path.isfile(path),
        lambda: getcorpus.plan(code, gloss),
        lambda p: getcorpus.build(code, gloss, say=say, progress=p), "each collection's own")
    wants = wants_list(code, gloss)
    if wants is not False:
        files = [getfreq.path_for(code), getfreq.meta_for(code)]
        add("frequency:%s" % L.key, "frequency", "how common each word is", files, getfreq.installed(code),
            lambda: getfreq.plan(code), lambda p: getfreq.build(code, say=say, progress=p, by="pack"), "CC BY-SA 4.0",
            maybe=wants is None)
    locales = [x for x in dict.fromkeys((L.code, G.code, getarasaac.BASE_LOCALE)) if getarasaac.offered(x)[0]]
    add("pictograms:%s" % "+".join(sorted(locales)), "pictograms", "ARASAAC's words for its pictograms",
        [getarasaac.index_path(x) for x in locales], set(locales) <= set(getarasaac.locales_here()),
        lambda: download.plan(sum((getarasaac.MEASURED["locales"].get(x) or {}).get("raw", 0) for x in locales), measured=True),
        lambda p: getarasaac.build(tuple(locales), lists_only=True, say=say, progress=p,
                                     update=set(locales) <= set(getarasaac.locales_here())), getarasaac.LICENCE)
    add("wordnet", "wordnet", "WordNet's classes and synonyms", [getsyn.OUT, getsyn.lex_out()],
        getsyn.installed() and getsyn.lexnames_installed(), getsyn.plan,
        lambda p: getsyn.get(say=say, force=True, progress=p), "WordNet 3.0 licence")
    if "analyzer" not in without:
        for name, item in _analyzers(L.key):
            mb = analysispins.PROGRAM_MB[name]
            size = mb * 1_000_000 + (analysispins.UDPIPE_MODELS[L.code]["bytes"] if name == "udpipe" else 0)
            add("analyzer:%s" % item, "analyzer", "the analyzer %s" % name,
                [getanalysis.model_path(L.code)] if name == "udpipe" else [],
                getanalysis.package_here(name) and (name != "udpipe" or getanalysis.model_here(L.code)),
                lambda size=size: download.plan(size, kept=size * 2), lambda p, item=item: getanalysis.build([item], say=say),
                analysispins.MODEL_LICENCE if name == "udpipe" else "GPL-3.0")
    if "model" not in without:
        s = getsentmodel.sizes()
        add("model", "model", "the sentence model (LaBSE)", [], getsentmodel.installed(),
            lambda: download.plan(s["download"], measured=True, kept=s["kept"] or s["kept_fallback"], have=s["have"]),
            lambda p: getsentmodel.build(say=_model_says(p)), sentmodelpins.MODEL_LICENCE)
    return out


def _model_says(progress):
    """getsentmodel.build's say(line, done, total), as the others' two."""
    last = [None]

    def told(line, done=None, total=None):
        if line != last[0]:
            last[0] = line
            say(line)
        if done is not None:
            progress(done, total)
    return told


def cannot(code, gloss, without=()):
    """What this computer lacks for the pair, in sentences, each with what to do."""
    import getanalysis
    import getsentmodel
    import runtime
    import wordpack
    out = []
    mine = environment_python()
    in_it = mine and os.path.realpath(sys.executable) == os.path.realpath(mine)
    if "model" not in without:
        why = getsentmodel.cannot_run(None if in_it else tuple(int(x) for x in _env_python()))
        if why:
            out.append(why + " `--without model` builds the pack without it: fewer of its sentences are checked.")
    if "analyzer" not in without and any(n == "starlang" for n, _i in _analyzers(code)) \
            and not getanalysis.package_here("starlang") and not getanalysis.compiler():
        out.append("The Turkish analyzer is compiled on this computer, and no C compiler is here (on Debian and Ubuntu: "
                   "the package build-essential; on a Mac: xcode-select --install). `--without analyzer` builds the pack "
                   "without it: the part each word plays in its sentence is then not said.")
    need = PLAIN_MB if "model" in without else MODEL_MB
    free = wordpack._available_mb()
    if free is not None and free < need:
        out.append("This computer has %.1f GB of memory free, and the build needs about %.1f GB: close something."
                   % (free / 1000, need / 1000))
    if runtime.WIN and len(ROOT) > 120:
        out.append("The folder's path is long for Windows (%s). Put the packs' folder near the top of the disk." % ROOT)
    return out


def _env_python():
    """The Python environment.yml asks for, as (major, minor)."""
    import runtime
    for name, spec in runtime.env_spec()["conda"]:
        if name == "python":
            return spec.split("=")[-1].split(".")[:2]
    return sys.version_info[:2]


def needs(code, gloss, without=()):
    import version
    import wordpack
    checked(code, gloss)
    nobodys_tree()
    bring_back()
    out = []
    for p in _pieces(code, gloss, without):
        x = {k: p[k] for k in ("id", "kind", "title", "here", "licence")}
        x["maybe"] = bool(p.get("maybe"))
        x["recipe"] = _recipe(p["kind"])
        try:
            pl = p["plan"]() or {}
        except Exception as e:                                 # noqa: BLE001 -- a size nobody answered is not known
            say("the size of %s is not known: %s" % (p["title"], e))
            pl = {}
        x.update(download=pl.get("download"), kept=pl.get("kept"), peak=pl.get("disk_peak"), have=pl.get("have") or 0)
        out.append(x)
    return {"contract": CONTRACT, "pair": "%s-%s" % (code, gloss), "name": name_of(code, gloss), "pieces": out,
            "cannot": cannot(code, gloss, without), "environment": environment_python() or "",
            "environment_costs": ENVIRONMENT, "pack_room": PACK_ROOM,
            "version": version.VERSION, "rules": wordpack.PACK_RULES, "format": wordpack.PACK_FORMAT}


@contextlib.contextmanager
def _roomy():
    """A dictionary is written with its pages kept in memory (up to 800 MB) and not read again from the disk one by one:
    the last pass of the English one asks for its pages in no order, and on a disk that turns it took longer than all the
    rest.  The file is the same."""
    import lookup
    was = lookup.create

    def create(path):
        c = was(path)
        c.execute("PRAGMA cache_size = -800000")
        return c
    lookup.create = create
    try:
        yield
    finally:
        lookup.create = was


def get(code, gloss, piece, without=()):
    """Fetch one piece -> its files with their sha256, as they arrived: the sentence model later writes what it thinks
    of each sentence into the sentences' own file."""
    import packpublish
    checked(code, gloss)
    nobodys_tree()
    p = next((x for x in _pieces(code, gloss, without) if x["id"] == piece), None)
    if p is None:
        raise Stop("%s is no piece of the pack %s %s." % (piece, code, gloss))
    with _roomy():
        p["get"](_Progress())
    q = next((x for x in _pieces(code, gloss, without) if x["id"] == piece), None)
    if q is None or not q["here"]:
        raise Stop("%s did not arrive." % p["title"].capitalize())
    if p["kind"] == "sentences":
        _all_collections(p["files"][0])
        _well_cut(code, p["files"][0])
    return {"piece": piece, "recipe": _recipe(p["kind"]), "licence": p["licence"],
            "files": [{"path": os.path.relpath(f, ROOT).replace(os.sep, "/"), "bytes": os.path.getsize(f),
                       "sha256": packpublish.sha256_of(f)} for f in p["files"] if os.path.isfile(f)]}


def _well_cut(code, path):
    """THE SENTENCES OF A LANGUAGE WITHOUT SPACES ARE CUT BY ITS OWN PROGRAM, or the work stops.  On somebody's computer
    the dictionary's longest match stands in for it; a pack for everybody is not made the poorer way without a word."""
    import corpus
    import languages
    import lookup
    import packpublish
    L = languages.get_or_default(code)
    want = corpus.CUT_RULES_FOR.get(L.code, 1)
    if want < 2:
        return
    c = packpublish._ro(path)
    try:
        had = int(packpublish._meta(c).get("cut_rules") or 1)
        some = [s for (s,) in c.execute("SELECT src FROM pair LIMIT 20")]
    finally:
        c.close()
    if had < want or not any(lookup._cutter_words(s, L) for s in some):
        os.unlink(path)
        raise Stop("The program that divides %s into words did not do it. Nothing was built; the same line tries again."
                   % L.name)


def _all_collections(path):
    """A COLLECTION THAT COULD NOT BE HAD STOPS THE WORK.  On somebody's computer the sentences are made without it and
    the page says so; a pack for everybody is not published poorer because a server was asleep that night."""
    import packpublish
    c = packpublish._ro(path)
    try:
        state = packpublish._json(packpublish._meta(c).get("outside"), {}) or {}
    finally:
        c.close()
    failed = ["%s (%s)" % (k, (v or {}).get("why") or "it does not say why") for k, v in sorted(state.items())
              if (v or {}).get("state") not in ("taken", "left out by you")]
    if failed:
        os.unlink(path)
        raise Stop("A collection of sentences could not be had: %s. Nothing was built; the same line tries again."
                   % "; ".join(failed))


# ---------------------------------------------------------------- the build

def bring_back():
    """What waited aside is in its place again: a pair that was built before another one finds its downloads, and what the
    sentence model said of its sentences, which is kept with them."""
    import corpus
    import lookup
    for folder in (corpus.CORPUS_DIR, lookup.DICT_DIR):
        aside = folder.rstrip("/\\") + "-aside"
        if os.path.isdir(aside):
            os.makedirs(folder, exist_ok=True)
            for name in os.listdir(aside):
                if not os.path.exists(os.path.join(folder, name)):
                    os.replace(os.path.join(aside, name), os.path.join(folder, name))


def set_aside(code, gloss):
    """THE SAME PACK WHATEVER WAS BUILT BEFORE IT.  The builder looks at what else is in corpus/ and dict/ (the largest
    corpus that holds the gloss language counts its commonest words; a frequency list that is here is used), so what is
    another pair's waits in corpus-aside/ and dict-aside/ while this one is built."""
    import corpus
    import getfreq
    import lookup
    here = [p for x in _pieces(code, gloss) for p in x["files"]]
    bring_back()
    lists = {getfreq.path_for(code), getfreq.meta_for(code)} if wants_list(code, gloss) else set()
    for folder in (corpus.CORPUS_DIR, lookup.DICT_DIR):
        aside = folder.rstrip("/\\") + "-aside"
        os.makedirs(folder, exist_ok=True)
        os.makedirs(aside, exist_ok=True)
        for name in os.listdir(folder):
            p = os.path.join(folder, name)
            if not os.path.isfile(p) or name in NOBODYS:
                continue
            if name.endswith((".freq.txt", ".freq.json")):
                if p in lists:
                    continue
            elif p in here:
                continue
            os.replace(p, os.path.join(aside, name))


def build(code, gloss, without=()):
    """The pair's pack, with everything installed used and no list of sounds asked (its own file is made by split)."""
    import packpublish
    import soundlist
    import wordpack
    checked(code, gloss)
    nobodys_tree()
    if os.environ.get("PYTHONHASHSEED") != "0":
        raise Stop("This step is run by pack.py, which fixes the order Python keeps its sets in: PYTHONHASHSEED=0.")
    missing = [p["title"] for p in _pieces(code, gloss, without) if not p["here"]]
    if missing:
        raise Stop("Not here yet: %s." % ", ".join(missing))
    set_aside(code, gloss)
    try:
        with soundlist.not_asked(), _without(code, without):
            path = wordpack.build(code, gloss, say=say, progress=_Progress(),
                                  sentence_model=False if "model" in without else None)
    finally:
        _programs_stop(without)
    c = packpublish._ro(path)
    try:
        meta = packpublish._meta(c)
    finally:
        c.close()
    model = packpublish._json(meta.get("model"), {}) or {}
    if "model" not in without and not model.get("used"):
        raise Stop("The sentence model is here and the build did not use it: %s." % (model.get("why") or "it does not say why"))
    return {"path": path, "bytes": os.path.getsize(path), "sha256": packpublish.sha256_of(path), "built": meta.get("built"),
            "rules": int(meta.get("rules") or 0), "format": int(meta.get("format") or 0)}


@contextlib.contextmanager
def _without(code, without):
    """The build with the analyzers left out, where the person said so: they may be here for another pack."""
    if "analyzer" not in without:
        yield
        return
    import analyzer
    analyzer.reset(())
    analyzer._defaults_loaded = True
    try:
        yield
    finally:
        analyzer._defaults_loaded = False


def _programs_stop(without):
    """The two programs a build starts are ended with it, so that their memory is counted and given back."""
    import getanalysis
    import getsentmodel
    for stop in (getanalysis.stop_worker, getsentmodel.stop_worker):
        with contextlib.suppress(Exception):
            stop()


def tools(code, without=()):
    """The credits of what read the sentences: the analyzer of the language and the sentence model."""
    import analysispins
    import analyzer
    import sentmodelpins
    out = []
    if "analyzer" not in without:
        for name in dict.fromkeys(x for x in (analyzer.MORPHOLOGY.get(code), analyzer.SYNTAX.get(code)) if x):
            if name == "udpipe":
                licence, credit, home = analysispins.MODEL_LICENCE, analysispins.MODEL_CREDIT, analysispins.MODEL_PAGE
            elif name in ("farahidi", "starlang"):
                licence = {"farahidi": "GPL-3.0-or-later", "starlang": "GPL-3.0"}[name]
                credit, home = name.capitalize(), ""
            else:
                continue                                       # Parseh's own environment cuts Japanese and Chinese
            out.append({"key": "analyzer:%s" % name, "name": credit, "licence": licence, "home": home,
                        "as": "read the sentences; its model is not in the pack, only what it said of each"})
    if "model" not in without:
        out.append({"key": "model:labse", "name": sentmodelpins.MODEL_CREDIT, "licence": sentmodelpins.MODEL_LICENCE,
                    "home": "https://huggingface.co/" + sentmodelpins.MODEL_REPO,
                    "as": "compared the sentences with their translations; nothing of it is in the pack but its choices"})
    return out


# ---------------------------------------------------------------- the published files

def sounds_list(code):
    """The language's list of sounds as a piece of its own, got after the build (only Persian declares one today)."""
    import languages
    import soundlist
    lists = soundlist.lists(languages.get_or_default(code).code)
    return lists[0] if lists else None


def get_sounds(code):
    import languages
    import packpublish
    import soundlist
    decl = sounds_list(code)
    if decl is None:
        return {"none": True}
    sid = "%s.%s" % (languages.get_or_default(code).code, decl["key"])
    soundlist.build(sid, say=say, progress=_Progress())
    files = [soundlist.path_for(sid)]
    return {"piece": "sounds:%s" % sid, "licence": (decl.get("credit") or {}).get("licence") or "",
            "files": [{"path": os.path.relpath(f, ROOT).replace(os.sep, "/"), "bytes": os.path.getsize(f),
                       "sha256": packpublish.sha256_of(f)} for f in files]}


def split(code, gloss, folder, build_name, parseh="", inputs=(), without=()):
    """The published files in `folder` (emptied of an earlier try of the same), read by the guard, their sizes and
    figures -> everything the record and the report say of them."""
    import packpublish
    import wordpack
    checked(code, gloss)
    pair = packpublish.pair_name(code, gloss)
    os.makedirs(folder, exist_ok=True)
    for what in ("words", "pict", "sounds"):
        for end in (".db", ".db.gz"):
            with contextlib.suppress(FileNotFoundError):
                os.unlink(os.path.join(folder, "%s.%s%s" % (pair, what, end)))
    got = packpublish.split(wordpack.path_for(code, gloss), folder, build_name, parseh=parseh, inputs=inputs,
                            tools=tools(code, without), say=say)
    say("the guard reads the files")
    bad = packpublish.guard(folder, pair)
    if bad:
        raise Stop("These files may not be published:\n" + "\n".join("  - " + b for b in bad))
    files = {}
    for what in ("words", "pict", "sounds"):
        if got[what]:
            say("the sizes of %s" % os.path.basename(got[what]))
            files[what] = dict(packpublish.pressed(got[what]), licence=licence_of(got[what]), credits=credits_in(got[what]))
            if what == "sounds" and not packpublish.PUBLISH_SOUNDS:
                files[what]["held"] = packpublish.SOUNDS_HELD
    return {"pair": pair, "build": build_name, "files": files, "figures": packpublish.figures(folder, pair),
            "content": packpublish.content_of(folder, pair)}


def credits_in(path):
    import packpublish
    c = packpublish._ro(path)
    try:
        return packpublish._json(packpublish._meta(c).get("credits"), []) or []
    finally:
        c.close()


def licence_of(path):
    """The licence a published file is under as a whole: a file's own word, and CC BY-SA 4.0 for the words."""
    import packpublish
    c = packpublish._ro(path)
    try:
        return packpublish._meta(c).get("licence") or packpublish.BYSA4
    finally:
        c.close()


def tried(folder, pair, work):
    import packpublish
    if os.path.isdir(work) and os.listdir(work):
        raise Stop("The place to try the pack in is not empty: %s" % work)
    os.makedirs(work, exist_ok=True)
    try:
        t = packpublish.tried(folder, pair, work)
        if t.get("unsaid"):                                    # a language with a list of sounds: the report says both
            t["sounds"] = ["As published: " + packpublish.unsaid_said(t["unsaid"])] + (
                ["With the list of sounds: " + packpublish.unsaid_said(t["unsaid_with"])] if t.get("unsaid_with") else [])
        return t
    finally:
        shutil.rmtree(work, ignore_errors=True)


def guarded(folder, pair=None):
    import packpublish
    bad = packpublish.guard(folder, pair)
    if bad:
        raise Stop("These files may not be published:\n" + "\n".join("  - " + b for b in bad))
    return {"ok": True}


# ---------------------------------------------------------------- the command

def _used():
    """The most memory this step took, its own programs included, in MB; None where the system does not say (Windows)."""
    try:
        import resource
    except ImportError:
        return None
    k = 1 << 20 if sys.platform == "darwin" else 1 << 10
    own = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return (own + resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss) // k


def _run(argv):
    import argparse
    ap = argparse.ArgumentParser(prog="packbuild.py", add_help=False)
    ap.add_argument("verb")
    ap.add_argument("words", nargs="*")
    ap.add_argument("--without", action="append", default=[], choices=("model", "analyzer"))
    ap.add_argument("--build", default="")
    ap.add_argument("--parseh", default="")
    ap.add_argument("--inputs", default="")
    ap.add_argument("--work", default="")
    a = ap.parse_args(argv)
    w, v = a.words, a.verb
    if v == "pairs":
        import version
        import wordpack
        return {"contract": CONTRACT, "keeps": KEEPS, "version": version.VERSION, "format": wordpack.PACK_FORMAT, "rules": wordpack.PACK_RULES,
                "pairs": [{"code": c, "gloss": g, "pair": "%s-%s" % (c, g), "name": name_of(c, g)} for c, g in pairs()]}
    if v == "environment":
        return environment()
    if v == "needs":
        return needs(w[0], w[1], a.without)
    if v == "get":
        return get(w[0], w[1], w[2], a.without)
    if v == "build":
        return build(w[0], w[1], a.without)
    if v == "sounds":
        return get_sounds(w[0])
    if v == "split":
        inputs = ()
        if a.inputs:
            with open(a.inputs, encoding="utf-8") as f:
                inputs = json.load(f)
        return split(w[0], w[1], os.path.abspath(w[2]), a.build, a.parseh, inputs, a.without)
    if v == "try":
        return tried(os.path.abspath(w[0]), w[1], os.path.abspath(a.work))
    if v == "guard":
        return guarded(os.path.abspath(w[0]), w[1] if len(w) > 1 else None)
    raise Stop("packbuild.py has no step “%s”." % v)


def _told_to_end(*_a):
    raise KeyboardInterrupt


def main(argv=None):
    global _OUT
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        print(__doc__.strip())
        return 2
    out, _OUT = sys.stdout, sys.stdout
    if hasattr(out, "reconfigure"):
        out.reconfigure(encoding="utf-8")
    ok = False
    with contextlib.suppress(ValueError, AttributeError, OSError):    # told to end: as a Ctrl-C, so its programs end with it
        signal.signal(signal.SIGTERM, _told_to_end)
    with contextlib.redirect_stdout(sys.stderr):
        try:
            _emit("result", **(_run(argv) or {}))
            ok = True
        except (Stop, IndexError) as e:
            _emit("stop", why=str(e) if isinstance(e, Stop) else "packbuild.py %s: something is missing in the line" % argv[0])
        except KeyboardInterrupt:
            _emit("stop", why="Stopped.")
        except SystemExit as e:                                # the getters stop with their sentence
            _emit("stop", why=str(e))
        except Exception as e:                                 # noqa: BLE001 -- said in words, the rest in the log
            import traceback
            traceback.print_exc()
            _emit("stop", why="%s%s" % ("" if str(e) else type(e).__name__, str(e)))
        _emit("used", mb=_used())
    _OUT = None
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
