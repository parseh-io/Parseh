# SPDX-License-Identifier: GPL-3.0-or-later
"""A stretch of a fixture book or video, with one glossed chunk picked in it, whose gloss is taken off, asked for and given
back (lib/glossregion.py).  Used by the function tests of glosses; `td` is a folder of the test's own."""
import glob
import json
import os
import shutil

from door import ROOT

FIX = os.path.join(str(ROOT), "tests", "fixtures")
BOOKS = sorted(glob.glob(os.path.join(FIX, "books", "*", "mini-*", "book.json")))
VIDEOS = sorted(glob.glob(os.path.join(FIX, "videos", "*", "*", "video.json")))
GLOSS = ("kana", "tr", "voc", "en")


def use(module):
    """One of Parseh's modules, read when it is asked for: a scene file is read before they can be."""
    return __import__(module)


def fence(doc):
    return "```json\n" + json.dumps(doc, ensure_ascii=False, indent=1) + "\n```"


def data_of(prompt):
    """The JSON the prompt ends with: the last ```json fence in it."""
    a = prompt.rindex("```json") + len("```json")
    return json.loads(prompt[a:prompt.rindex("```")])


def snap(d):
    """Every file under d -> its bytes."""
    out = {}
    for base, _dirs, files in os.walk(d):
        for f in files:
            p = os.path.join(base, f)
            with open(p, "rb") as fh:
                out[os.path.relpath(p, d)] = fh.read()
    return out


def required(L):
    return (["kana"] if L.reading else []) + (["tr"] if L.require_tr else []) + ["en"]


def todos(doc, key):
    """[(unit, j, chunk)] for every chunk the prompt marks as to do."""
    return [(u, j, c) for u in doc[key] for j, c in enumerate(u.get("chunks") or [])
            if c.get("todo")]


class Book:
    """A scratch copy of one fixture edition, a glossed chunk picked in it,
    and the region round it."""

    def __init__(self, td, bj):
        src = os.path.dirname(bj)
        self.d = os.path.join(td, "%d" % len(os.listdir(td)),
                              os.path.basename(src))
        shutil.copytree(src, self.d, ignore=shutil.ignore_patterns(
            "reader", "*.pdf", "*.aux", "*.log", "*.toc", "*.out"))
        with open(bj, encoding="utf-8") as f:
            self.name = "%s [%s]" % (os.path.basename(src), json.load(f)["language"])
        b = use('books').Book(self.d)
        self.L, self.G = b.lang, b.gloss_lang
        ch = next(c for c in use('texwrite').book_chapters(self.d) if c["file"] == "ch1.tex")
        self.p, self.base, self.chapter = ch["path"], ch["first"], ch["chapter"]
        recs = self.recs()
        glossed = [r for r in recs if r["macro"] != "chp"
                   and all(r[f].strip() for f in required(self.L))]
        assert glossed, self.name
        # a glossed chunk that is not the first, in a sentence of more than
        # one chunk, so that there is something round it on every side
        size = lambda r: sum(1 for x in recs if x["label"] == r["label"])
        self.k = next((r["index"] for r in glossed if r["index"] and size(r) > 1),
                      glossed[0]["index"])
        self.old = {f: recs[self.k][f] for f in GLOSS if recs[self.k][f].strip()}
        self.n = self.base + self.k
        self.first = self.base + max(0, self.k - 1)
        self.last = self.base + min(len(recs) - 1, self.k + 1)
        self.before = snap(self.d)

    def recs(self):
        return use('texwrite').read_chunks(self.p)

    def delete(self, k=None):
        k = self.k if k is None else k
        r = self.recs()[k]
        use('texwrite').edit_chunk(self.p, k, {f: "" for f in GLOSS if f in r["fields"]
                                 and (f != "kana" or self.L.reading)})

    def prompt(self, first=None, last=None, **mode):
        return use('glossregion').book_prompt(self.d, self.first if first is None else first,
                              self.last if last is None else last, **mode)

    def apply(self, doc, first=None, last=None, **mode):
        return use('glossregion').book_apply(self.d, self.first if first is None else first,
                             self.last if last is None else last,
                             doc if isinstance(doc, str) else fence(doc), **mode)

    def shown(self, r):
        """The file's records for the chunks a prompt answer covers."""
        return self.recs()[r["first"] - self.base:r["last"] - self.base + 1]


class Video:
    def __init__(self, td, vj):
        src = os.path.dirname(vj)
        self.d = os.path.join(td, "%d" % len(os.listdir(td)),
                              os.path.basename(src))
        shutil.copytree(src, self.d)
        with open(vj, encoding="utf-8") as f:
            meta = json.load(f)
        self.meta = meta
        self.name = "%s [%s]" % (os.path.basename(src), meta["language"])
        self.L = use('check_annotations').video_language(self.d, meta)
        self.G = use('check_annotations').video_gloss(meta)
        segs = self.segs()
        cands = [(i, k) for i, sg in enumerate(segs) if i and not sg.get("plain")
                 for k, c in enumerate(sg.get("chunks") or [])
                 if use('check_annotations').required(c, self.L) and use('check_annotations').complete(c, self.L)]
        assert cands, self.name
        self.i, self.k = next(((i, k) for i, k in cands if len(segs[i]["chunks"]) > 1), cands[0])
        c = segs[self.i]["chunks"][self.k]
        self.old = {f: c[f] for f in GLOSS if (c.get(f) or "").strip()}
        self.frm, self.to = max(0, self.i - 1), min(len(segs) - 1, self.i + 1)
        self.before = snap(self.d)

    def segs(self):
        return use('annwrite').read(self.d)["segments"]

    def chunk(self):
        return self.segs()[self.i]["chunks"][self.k]

    def delete(self):
        use('annwrite').edit_chunk(self.d, self.i, self.k,
                     {f: "" for f in GLOSS if f != "kana" or self.L.reading})

    def fraction(self):
        """Caption i made to begin half a second later, in annotations.json
        and transcript.txt alike -- the checker holds the one to the other --
        as a transcript with fractions has it.  -> its start now."""
        ann = use('annwrite').read(self.d)
        was = ann["segments"][self.i]["start"]
        path = os.path.join(self.d, "transcript.txt")
        caps = use('check_annotations').parse_transcript(path, self.L)
        (c,), = [[c for c in caps if c["start"] == was]]
        c["start"] = ann["segments"][self.i]["start"] = was + 0.5
        with open(path, "w", encoding="utf-8") as f:
            f.write(use('check_annotations').transcript_text(caps))
        use('annwrite').write(self.d, ann)
        return was + 0.5

    def prompt(self, frm=None, to=None, **mode):
        return use('glossregion').video_prompt(self.d, self.frm if frm is None else frm,
                               self.to if to is None else to, **mode)

    def apply(self, doc, frm=None, to=None, **mode):
        return use('glossregion').video_apply(self.d, self.frm if frm is None else frm,
                              self.to if to is None else to,
                              doc if isinstance(doc, str) else fence(doc), **mode)

    def todo(self, doc):
        (u, j, c), = [x for x in todos(doc, "captions")
                      if x[0]["i"] == self.i and x[1] == self.k]
        return u, j, c
