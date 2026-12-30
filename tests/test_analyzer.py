# SPDX-License-Identifier: GPL-3.0-or-later
"""The optional analyzers, from the common records to what uses them (a0.6.0).

    python3 -m unittest discover -s tests -p test_analyzer.py

Standard library only, under any Python: the backends here are fakes, and the three
real adapters are held to saved output or to fakes of the two calls they make.  What
the real programs answer is tests/analyzer_real.py's business, in their environment.
Temporary stores and dictionaries throughout; nothing under config/ is touched.
"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import analysisconfig      # noqa: E402
import analysispins        # noqa: E402
import analyzer as A       # noqa: E402
import analyzer_farahidi   # noqa: E402
import analyzer_starlang   # noqa: E402
import analyzer_udpipe     # noqa: E402
import chunker             # noqa: E402
import evidence            # noqa: E402
import getanalysis         # noqa: E402
import lookup              # noqa: E402
import lookupassist        # noqa: E402


class Fake:
    """A backend that reads each space-separated word as itself, upper-cased as a
    lemma, each word's head the next word, and can be told to misbehave."""
    def __init__(self, name="udpipe", codes=("en", "de", "fa", "ar", "tr", "it", "hi", "es", "fr"), usable=True):
        self.name, self.codes, self.usable = name, codes, usable
        self.calls, self.version, self.mangle, self.fail = 0, "1", None, None

    def languages(self):
        return self.codes

    def status(self, code):
        return {"package": True, "resource": self.usable, "usable": self.usable, "loaded": False,
                "version": self.version, "resource_id": "fake", "why": "" if self.usable else "not here"}

    def analyze(self, code, text, syntax=False, context=""):
        self.calls += 1
        if self.fail:
            raise A.BackendError(self.fail)
        tokens = []
        spans = A.source_tokens(text)
        for i, (s, e) in enumerate(spans):
            word = A.Word(id="s0.w%d" % (i + 1), token="t%d" % i, source=self.name, status=A.CONTEXTUAL,
                          lemma=text[s:e].upper(), upos="NOUN", feats={"Number": "Sing"},
                          head="s0.w%d" % (i + 2) if syntax and i + 1 < len(spans) else None,
                          relation="det" if syntax and i + 1 < len(spans) else "root" if syntax else None,
                          start=s, end=e, surface=text[s:e])
            tokens.append(A.Token(id="t%d" % i, start=s, end=e, surface=text[s:e], sentence="s0", words=(word,)))
        r = A.Result(language=code, text=text, outcome=A.OK, context=context, backend=self.name,
                     resources=(A.Resource(self.name, self.version, "fake"),),
                     sentences=(("s0", 0, len(text)),), tokens=tuple(tokens))
        return self.mangle(r) if self.mangle else r


def simple(text, tokens=()):
    return A.Result(language="en", text=text, outcome=A.OK, sentences=(("s0", 0, len(text)),), tokens=tuple(tokens))


CONLLU = """# newdoc
# sent_id = 1
# text = Zum Haus  gehen wir.
1-2\tZum\t_\t_\t_\t_\t_\t_\t_\tTokenRange=0:3
1\tZu\tzu\tADP\tAPPR\t_\t3\tcase\t_\t_
2\tdem\tder\tDET\tART\tCase=Dat\t3\tdet\t_\t_
3\tHaus\tHaus\tNOUN\tNN\tCase=Dat|Number=Sing\t0\troot\t_\tSpacesAfter=\\s\\s|TokenRange=4:8
3.1\tleer\t_\t_\t_\t_\t_\t_\t_\t_
4\tgehen\tgehen\tVERB\tVVFIN\t_\t3\tacl\t_\tTokenRange=10:15

# sent_id = 2
1\tgehen\tgehen\tVERB\tVVFIN\t_\t0\troot\t_\tTokenRange=16:21

"""


class Parsed:
    pass


def arabic(**kw):
    from dataclasses import make_dataclass
    a = dict(diacritized="كَتَبَ", lemma="كَتَبَ", root="كتب", stem="كَتَب", pos="فعل", tense="ماض", gender=None,
             number=None, person="غائب", voice="معلوم", proclitics=(), enclitics=(), inflections=(), score=0.5)
    a.update(kw)
    return make_dataclass("Analysis", list(a))(**a)


def dictionary(folder, code, rows):
    """A small dictionary: [(headword, pos, sense, [forms])]."""
    path = os.path.join(folder, "%s.db" % code)
    c = lookup.create(path)
    for head, pos, sense, forms in rows:
        cur = c.execute("INSERT INTO entry (headword, translit, ipa, pos, sense, sense_tags) VALUES (?,?,?,?,?,?)",
                        (head, "", "", pos, sense, ""))
        for f in list(forms) + [head]:
            c.execute("INSERT INTO form (form, entry_id, note) VALUES (?,?,?)", (f, cur.lastrowid, ""))
    c.commit()
    c.close()


class Lemmas(Fake):
    """A backend that reads each word as the table says."""
    def __init__(self, table, contextual=True, upos="VERB", **kw):
        super().__init__(**kw)
        self.table, self.contextual, self.upos = table, contextual, upos

    def analyze(self, code, text, syntax=False, context=""):
        r = super().analyze(code, text, syntax, context)
        toks = []
        for t in r.tokens:
            lemma = self.table.get(t.surface)
            status = A.CONTEXTUAL if self.contextual else A.LEXICAL
            word = A.Word(id=t.words[0].id, token=t.id, source=self.name, status=status, lemma=lemma, upos=self.upos,
                          start=t.start, end=t.end, surface=t.surface)
            sel = A.Selection(source=self.name, lemma=lemma, lemma_status=status) if lemma else None
            toks.append(A.Token(**dict(A._fields(t), words=(word,), selection=sel)))
        return A.Result(**dict(A._fields(r), tokens=tuple(toks)))


class Lookup(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        p = mock.patch.object(lookup, "DICT_DIR", self.td.name)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(A.reset)
        dictionary(self.td.name, "it", [("andare", "verb", "to go", ["vado"]),
                                        ("casa", "noun", "house", []), ("cane", "noun", "dog", ["cani"]),
                                        ("canare", "verb", "to bay", ["cane"])])

    def look(self, text, mode, table, sentence="", **kw):
        A.reset([Lemmas(table, **kw)])
        r = lookup.look_up("it", text)
        return lookupassist.apply("it", r, text, sentence, mode)

class SpokenAndAnalyzers(unittest.TestCase):
    """The normaliser reads for the analyzer, the analyzer chooses among the normaliser's readings (a0.6.0)."""
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        p = mock.patch.object(lookup, "DICT_DIR", self.td.name)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(A.reset)
        dictionary(self.td.name, "fa", [("خانه", "noun", "house", []), ("خون", "noun", "blood", []),
                                        ("کتاب", "noun", "book", [])])
        self.seen = []

    def backend(self, table):
        seen = self.seen

        class B(Fake):
            def analyze(s, code, text, syntax=False, context=""):
                seen.append(text)
                toks = []
                for i, (a, b) in enumerate(A.source_tokens(text)):
                    lemma, upos = table.get(text[a:b], (None, "NOUN"))
                    w = A.Word(id="s0.w%d" % (i + 1), token="t%d" % i, source="udpipe", status=A.CONTEXTUAL, lemma=lemma, upos=upos,
                               start=a, end=b, surface=text[a:b])
                    toks.append(A.Token(id="t%d" % i, start=a, end=b, surface=text[a:b], sentence="s0", words=(w,)))
                return A.Result(language=code, text=text, outcome=A.OK, backend="udpipe",
                                sentences=(("s0", 0, len(text)),), tokens=tuple(toks))
        A.reset([B(codes=("fa", "it"))])

class Boundaries(unittest.TestCase):
    def test_no_analyzer_is_imported_by_the_server_side_or_the_consumers(self):
        code = ("import sys; sys.path.insert(0, %r); import analyzer, getanalysis, evidence, lookupassist, chunker;"
                "print([m for m in ('ufal', 'farahidi', 'MorphologicalAnalysis', 'analyzer_udpipe', 'analyzer_farahidi',"
                " 'analyzer_starlang') if m in sys.modules])" % os.path.join(ROOT, "lib"))
        out = subprocess.run([sys.executable, "-S", "-c", code], capture_output=True, text=True)
        self.assertEqual(out.stdout.strip(), "[]", out.stderr)

class GoOnAtOnce(unittest.TestCase):
    """Start again pressed the moment the page says "stopped", an analyzer being installed (a0.8.8;
    tests/goonatonce.py).  pip runs for real on a list of nothing: no network is asked."""

    def test_the_folder_of_the_stopped_one_is_gone_before_it_says_stopped(self):
        import goonatonce
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        nothing = os.path.join(td.name, "nothing.txt")
        open(nothing, "w").close()
        pip = getanalysis._run_pip
        for p in (mock.patch.object(getanalysis, "FOLDER", os.path.join(td.name, "analysis")),
                  mock.patch.object(getanalysis, "_run_pip", lambda args, say: pip(args + ["--no-index"], say)),
                  mock.patch.object(getanalysis, "_requirements", lambda name: nothing)):
            p.start()
            self.addCleanup(p.stop)
        goonatonce.check(self, getanalysis, "_run_pip", lambda: getanalysis.start(["farahidi"]), td.name)


if __name__ == "__main__":
    unittest.main()
