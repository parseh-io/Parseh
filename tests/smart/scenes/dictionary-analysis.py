# SPDX-License-Identifier: GPL-3.0-or-later
"""Settings → Linguistic analysis (lib/analysispage.py) on a computer that has no analyzer yet: what it gets takes twenty
seconds and leaves the files the real one leaves (Hindi fails), and what it got answers from no program; a small German
dictionary.  And the analyzers at work (…/a book): the Italian fixture book and an analyzer that reads each word as a verb."""
import os

import scene as scenes
from door import ROOT
from scene import scene, shelf


def words(name, code, text, lemma, upos, chained=False):
    import analyzer
    spans, toks = analyzer.source_tokens(text), []
    for i, (a, b) in enumerate(spans):
        more = i + 1 < len(spans)
        w = analyzer.Word(id="s0.w%d" % (i + 1), token="t%d" % i, source=name, status=analyzer.CONTEXTUAL, lemma=lemma(text[a:b]), upos=upos, start=a, end=b, surface=text[a:b],
                          **({"feats": {"Number": "Sing"}, "head": "s0.w%d" % (i + 2) if more else None, "relation": "flat" if more else "root"} if chained else {}))
        toks.append(analyzer.Token(id="t%d" % i, start=a, end=b, surface=text[a:b], sentence="s0", words=(w,)))
    return analyzer.Result(language=code, text=text, outcome=analyzer.OK, backend=name, sentences=(("s0", 0, len(text)),), tokens=tuple(toks))


class Got:
    """What getanalysis registers, from the folder as it is."""
    def __init__(self, name, codes):
        self.name, self.codes = name, codes

    def languages(self):
        return self.codes

    def status(self, code):
        import getanalysis
        have = getanalysis.package_here(self.name) and (self.name != "udpipe" or getanalysis.model_here(code))
        return {"package": have, "resource": have, "usable": have, "loaded": False, "version": "1", "resource_id": "x", "why": "" if have else "not here"}

    def analyze(self, code, text, syntax=False, context=""):
        return words(self.name, code, text, lambda w: {"Männer": "mann"}.get(w, w.lower()), "NOUN")


def build(items, say=print):
    import time
    import analysispins
    import getanalysis
    time.sleep(20)
    if "udpipe:hi" in items:
        raise getanalysis.AnalysisError("pip stopped: the test's own failure")
    site = os.path.join(getanalysis.runtime_dir(), "lib", "python3.12", "site-packages")
    for item in items:
        name, _, code = item.partition(":")
        for d in analysispins.PACKAGES[name]:
            os.makedirs(os.path.join(site, d), exist_ok=True)
        if name == "rawi":
            os.makedirs(getanalysis.vocaliser_dir(), exist_ok=True)
            for f, (size, _sha) in analysispins.VOCALISER["files"].items():
                with open(os.path.join(getanalysis.vocaliser_dir(), f), "wb") as out:
                    out.truncate(size)
        if code:
            os.makedirs(getanalysis.models_dir(), exist_ok=True)
            with open(getanalysis.model_path(code), "wb") as f:
                f.truncate(analysispins.UDPIPE_MODELS[code]["bytes"])


def settings(s, other=False):
    s.door()
    import analysispins
    import analyzer
    import getanalysis
    import getstt
    import lookup
    scenes.LOADED["app"].bare()
    if other:
        scenes.LOADED["settings"].let_in()
    getanalysis.FOLDER, getstt.STT_DIR = str(s.tree / "analysis"), str(s.tree / "stt")          # nor a speech program, whose part the vocaliser would share
    getanalysis.build = build
    analyzer.reset([Got("udpipe", tuple(analysispins.UDPIPE_MODELS)), Got("farahidi", ("ar",)), Got("starlang", ("tr",))])
    lookup.DICT_DIR = str(s.tree / "dict")
    c = lookup.create(os.path.join(lookup.DICT_DIR, "de.db"))
    n = c.execute("INSERT INTO entry (headword, translit, ipa, pos, sense, sense_tags) VALUES ('mann','','','noun','man','')").lastrowid
    c.execute("INSERT INTO form (form, entry_id, note) VALUES ('mann',?,'')", (n,))
    c.commit()
    c.close()
    s.note("models", len(analysispins.UDPIPE_MODELS))
    s.opens("/settings/analysis/")


for name, other in (("dictionary-analysis", False), ("dictionary-analysis/another device", True)):
    at = scene(name)(lambda s, other=other: settings(s, other))

    @at.later("the choices")
    def choices(_s):
        import analysisconfig
        return analysisconfig.load()

    @at.later("Männer looked up")
    def looked(_s):
        """The call a book's panel and a video's both make."""
        import serve
        h = serve.Handler.__new__(serve.Handler)
        h.send_json = lambda out, code=200: out
        return h._lookup("de", {"text": "Männer", "sentence": "Die Männer gehen"}, "en")["words"]

    @at.later("the folder is there")
    def there(s):
        return (s.tree / "analysis").exists()


# ---------------------------------------------------------------- at work
ASKED = []
MINI = "italian/mini-it"


class Verbs:
    name = "udpipe"

    def languages(self):
        return ("it", "en", "de")

    def status(self, _code):
        return {"package": True, "resource": True, "usable": True, "loaded": True, "version": "1", "resource_id": "x", "why": ""}

    def analyze(self, code, text, syntax=False, context=""):
        ASKED.append(text)
        return words("udpipe", code, text, lambda w: w.lower() + "are", "VERB", True)


@shelf("dictionary-analysis")
def tree(tree):
    """The Italian fixture book with its glosses out, and for its first words a noun and a verb each."""
    import re
    import shutil
    import lookup
    import mobile_harness
    import texwrite
    root, d = tree / "root", tree / "root" / "books" / MINI
    (root / "youtube").mkdir(parents=True)
    os.symlink(str(ROOT / "lib"), str(root / "lib"))
    os.symlink(str(ROOT / "youtube" / "lib"), str(root / "youtube" / "lib"))
    shutil.copytree(ROOT / "tests/fixtures/books" / MINI, d, ignore=shutil.ignore_patterns("reader", ".reader-key"))
    ch = str(d / "ch1.tex")
    known = {w for r in texwrite.read_chunks(ch)[:6] for w in re.findall(r"[^\W\d_]+", r["fa"])}
    for r in texwrite.read_chunks(ch):
        texwrite.edit_chunk(ch, r["index"], {f: "" for f in ("tr", "voc", "en") if f in r["fields"]})
    c = lookup.create(str(tree / "dict" / "it.db"))
    for w in sorted(known):
        for head, pos in ((w, "noun"), (w + "are", "verb")):
            n = c.execute("INSERT INTO entry (headword, translit, ipa, pos, sense, sense_tags) VALUES (?,'','',?,'x','')", (head, pos)).lastrowid
            c.execute("INSERT INTO form (form, entry_id, note) VALUES (?,?,'')", (w, n))
    c.commit()
    c.close()
    mobile_harness.built_reader(d)


@scene("dictionary-analysis/a book", shelf="dictionary-analysis")
def book(s):
    scenes.LOADED["glosses-pages"].ready(s)
    import analyzer
    import lookup
    lookup.DICT_DIR = str(s.tree / "dict")
    analyzer.reset([Verbs()])
    s.note("reader", "/books/%s/reader/" % MINI)


@book.later("what the analyzer was asked")
def asked(_s):
    return list(ASKED)


@book.later("the chapters")
def chapters(s):
    import texwrite
    out = {}
    for p in sorted((s.tree / "root" / "books").rglob("ch1.tex")):
        out[p.parent.name] = {"text": p.read_text(encoding="utf-8"), "chunks": [r["fa"] for r in texwrite.read_chunks(str(p))]}
    return out


@book.later("the skill's files")
def skill(_s):
    import skills
    return sorted(skills.build("parseh-gloss").files)
