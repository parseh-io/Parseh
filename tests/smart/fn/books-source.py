# SPDX-License-Identifier: GPL-3.0-or-later
"""THE TEXT OF A BOOK TO BE MADE, out of the file it comes in (lib/sourcetext.py): a text, an EPUB, a PDF, cut into paragraphs; and where a
part goes in a book."""
import contextlib
import io
import os
import zipfile
from pathlib import Path

from fn import test

TWO = ["Il gatto dorme sul divano tutto il giorno.", "Il cane corre nel giardino con la palla."]
ONE = ('<html xmlns="http://www.w3.org/1999/xhtml"><head><title>x</title><style>p{}</style></head><body><h1>Capitolo primo</h1><p>Il gatto dorme <em>sul divano</em> tutto il giorno.</p>'
       "<p>12</p><p>Il cane corre&nbsp;nel giardino con la palla.</p></body></html>")
NEXT = '<html xmlns="http://www.w3.org/1999/xhtml"><body><h2>Capitolo secondo</h2><div><p>Poi arriva la sera.</p>una frase lasciata sola<p>E tutto tace.</p></div></body></html>'


def write(t, name, data):
    p = t.tmp / name
    p.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
    return str(p)


def epub(t, docs=(ONE, NEXT), nav=True, name="a.epub"):
    items = "".join('<item id="d%d" href="text/c%d.xhtml" media-type="application/xhtml+xml"/>' % (i, i) for i in range(len(docs)))
    items += '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>' if nav else ""
    spine = ('<itemref idref="nav"/>' if nav else "") + "".join('<itemref idref="d%d"/>' % i for i in range(len(docs)))
    with zipfile.ZipFile(t.tmp / name, "w") as z:
        z.writestr("META-INF/container.xml", '<?xml version="1.0"?><container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        z.writestr("OEBPS/content.opf", '<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0"><manifest>%s</manifest><spine>%s</spine></package>' % (items, spine))
        z.writestr("OEBPS/nav.xhtml", "<html><body><nav><ol><li>Capitolo primo</li><li>Capitolo secondo</li></ol></nav></body></html>")
        for i, doc in enumerate(docs):
            z.writestr("OEBPS/text/c%d.xhtml" % i, doc)
    return str(t.tmp / name)


def refused(*a, **k):
    import sourcetext
    try:
        sourcetext.recover(*a, **k)
    except sourcetext.SourceError as e:
        return str(e)
    return ""


@test("a text's paragraphs")
def _(t):
    import sourcetext
    for name, code, text, want in (
            ("blank lines part them, and the lines of one are joined", "it", "Il gatto dorme\nsul divano.\n\n\nIl cane\ncorre.\n\n", ["Il gatto dorme sul divano.", "Il cane corre."]),
            ("with no blank line each line is one", "it", "\n".join(TWO) + "\n", TWO),
            ("a word parted at a line's end is whole again", "it", "Il gatto dor-\nme sul divano.\n\nFine.\n", ["Il gatto dorme sul divano.", "Fine."]),
            ("Japanese lines are joined with no space", "ja", "猫は寝て\nいます。\n\n犬は走る。\n", ["猫は寝ています。", "犬は走る。"]),
            ("and Chinese", "zh", "我们的村子\n很小。\n\n山很高。\n", ["我们的村子很小。", "山很高。"]),
            ("a letter is as the edition has it, and what is no text goes", "fa", "\ufeffكتاب می\u200cخواهم\u200e\u00ad\u0000\n", ["كتاب می\u200cخواهم"]),
            ("a file with a mark of its bytes", "it", b"\xef\xbb\xbf" + TWO[0].encode(), TWO[:1]),
            ("one in UTF-16", "it", TWO[0].encode("utf-16"), TWO[:1])):
        t.eq(sourcetext.recover(write(t, "a.txt", text), code), want, name)
    t.eq(sourcetext.recover(write(t, "a.txt", "IL GATTO\n\nIl gatto dorme sul divano.\n\n12\n\nIl cane corre nel giardino.\n"), "it", drop=["^IL GATTO$"]),
         ["Il gatto dorme sul divano.", "Il cane corre nel giardino."], "a page's number, and the head it is told of, are left out")
    info = {}
    t.eq(sourcetext.recover(write(t, "a.txt", "Perché è così.\n".encode("cp1252")), "it", info=info), ["Perché è così."], "an old encoding is read")
    t.has(" ".join(info["warnings"]), "cp1252", "and said")
    info = {}
    t.eq(sourcetext.recover(write(t, "a.txt", "\n".join(TWO)), "it", pages=[0, 1], info=info), TWO, "pages asked of a text change nothing")
    t.has(" ".join(info["warnings"]), __import__("re").compile("page range.*ignored"), "and that is said")
    t.has(refused(str(t.tmp / "nothing.txt"), "it"), "no file", "a file that is not there is refused")
    t.has(refused(write(t, "a.txt", "x y z"), "it", pages=[5, 2]), "first not after the last", "and pages from the last to the first")


@test("an EPUB's paragraphs")
def _(t):
    import languages
    import sourcetext
    info = {}
    t.eq(sourcetext.recover(epub(t), "it", info=info), TWO + ["Poi arriva la sera.", "una frase lasciata sola", "E tutto tace."], "in its order, with no page's number and nothing of its table of contents")
    t.eq((info["kind"], info["headings"], info["documents"]), ("epub", [{"at": 0, "text": "Capitolo primo"}, {"at": 2, "text": "Capitolo secondo"}], [0, 2]), "its headings are told apart, each where it stands")
    words = {"ar": "مَرْحَبًا يا عالَم", "ca": "Bon dia, col·legues", "de": "Größe überall", "en": "Hello world", "es": "¿Qué tal, señor?", "fa": "می‌خواهم بروم", "fr": "« Où êtes-vous ? »", "hi": "नमस्ते दुनिया",
             "it": "Perché così", "ja": "東京へ行く", "tr": "Işık ılık iğde", "zh": "你好世界"}
    t.eq(sorted(words), sorted(languages.CODES), "every language has its words here")
    for code, text in words.items():
        t.eq(sourcetext.recover(epub(t, ["<html><body><p>%s</p></body></html>" % text], nav=False), code), [text], code + ": letter for letter")
    with zipfile.ZipFile(t.tmp / "b.epub", "w") as z:
        z.writestr("hello.txt", "hi")
    t.has(refused(str(t.tmp / "b.epub"), "it"), "table of contents", "a zip that is none is refused")
    t.has(refused(write(t, "x.epub", b"PK not a zip"), "it"), "could not be opened", "and a broken one")


# the full lines end within a point of one another (Helvetica 11), so that the last alone is short
PAGES = [[(92, "Il gatto dorme sul divano tutto il giorno e non si muove"), (72, "mai, nemmeno quando il cane abbaia forte alla porta e poi"), (72, "Si sveglia lentamente.")],
         [(92, "Il cane corre nel giardino con la palla rossa e salta sopra"), (72, "sopra la siepe bassa fino alla strada del paese vicino e poi si"), (72, "Tutti sono felici oggi.")]]


@test("a PDF's paragraphs")
def _(t):
    import inproc
    import pymupdf
    import sourcetext
    inproc.way = lambda: "here"

    def pdf(name, pages):
        doc = pymupdf.open()
        for lines in pages:
            page = doc.new_page()
            for i, (x, text) in enumerate(lines):
                page.insert_text((x, 80 + 16 * i), text, fontsize=11)
        return write(t, name, doc.tobytes())
    path = pdf("a.pdf", PAGES)
    ends = lambda got: [(p[:7], p.split(" ")[-1]) for p in got]
    a, b = ("Il gatt", "lentamente."), ("Il cane", "oggi.")
    t.eq(ends(sourcetext.recover(path, "it")), [a, b], "a paragraph is a first line set in, full lines, and a short one")
    t.eq([ends(sourcetext.recover(path, "it", pages=p)) for p in ([0, 0], [1, 1], [0, 1])], [[a], [b], [a, b]], "pages are counted from 0, the last one too")
    info = {}
    t.eq(sourcetext.recover(pdf("e.pdf", [[]]), "it", info=info), [], "one that is only pictures has none")
    t.has(" ".join(info["warnings"]), "no text layer", "and says why")
    t.has(refused(write(t, "bad.pdf", b"%PDF-1.4\nnot really a pdf\n"), "it"), "PDF could not be read", "a broken one is refused")


# ---------------------------------------------------------------- where a part goes
def making(t, chapters, last=None):
    """A book's folder with its source in paragraphs: {chapter: how many}."""
    d = t.tmp / ("book%d" % len(os.listdir(t.tmp)))
    p = d / "source/paras"
    p.mkdir(parents=True)
    for n, count in chapters.items():
        for i in range(count):
            (p / ("ch%d_p%02d.txt" % (n, i))).write_text("Frase %d.%d finita.\n" % (n, i), encoding="utf-8")
    if last:
        sorted(p.iterdir())[-1].write_text(last + "\n", encoding="utf-8")
    return d


def run(*args):
    import sourcetext
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = sourcetext.main([str(a) for a in args])
    return code, out.getvalue()


@test("a part put into a book")
def _(t):
    import sourcetext
    d, none = making(t, {1: 3, 2: 2}), making(t, {})
    t.eq([sourcetext.place(str(d), w) for w in ("new", "last", 1, 9)], [(3, 0), (2, 2), (1, 3), (9, 0)], "a new chapter, the last, one that is there, one that is not")
    t.eq([sourcetext.place(str(none), w) for w in ("new", "last")], [(1, 0), (1, 0)], "in an empty book it is the first")
    d, part = making(t, {1: 2}), write(t, "part.txt", "\n".join(TWO))
    (d / "source/clean.txt").write_text("Frase 1.0 finita.\nFrase 1.1 finita.\n", encoding="utf-8")
    names = lambda: sorted(p.name for p in (d / "source/paras").iterdir())
    before = names()
    code, said = run(part, "--lang", "it", "--book", d, "--chapter", "new", "--look")
    t.ok(code == 0 and "2 paragraphs" in said and "nothing written (--look): with --chapter new it would be ch2, paragraphs 00-01" in said, "a look says what it is and where it would go", said)
    t.eq(names(), before, "and writes nothing")
    code, said = run(part, "--lang", "it", "--book", d, "--chapter", "new")
    t.ok(code == 0 and "wrote ch2, paragraphs 00-01: ch2_p00.txt ... ch2_p01.txt" in said, "then it is written there", said)
    t.eq(((d / "source/paras/ch2_p01.txt").read_text(encoding="utf-8"), (d / "source/clean.txt").read_text(encoding="utf-8").splitlines()), (TWO[1] + "\n", ["Frase 1.0 finita.", "Frase 1.1 finita."] + TWO), "a paragraph a file, and at the end of the whole text")
    code, said = run(part, "--lang", "it", "--book", d, "--chapter", "last")
    t.eq(("wrote ch2, paragraphs 02-03" in said, names()[-1]), (True, "ch2_p03.txt"), "a next part goes on from there")
    code, said = run(t.tmp / "nothing.txt", "--lang", "it", "--book", d)
    t.eq((code, "no file to read" in said, names()[-1]), (2, True, "ch2_p03.txt"), "with no file it says so and changes nothing")
    code, said = run(part, "--lang", "it", "--out", t.tmp / "clean.txt", "--paras", t.tmp / "paras", "--tag", "ch7", "--start", "5")
    t.eq((code, sorted(os.listdir(t.tmp / "paras")), Path(t.tmp / "clean.txt").read_text(encoding="utf-8")), (0, ["ch7_p05.txt", "ch7_p06.txt"], "\n".join(TWO) + "\n"), "with no book it goes where it is told")


@test("a part cut inside a sentence")
def _(t):
    d, cut = making(t, {1: 1}, "Il gatto dorme sul divano e poi"), "si sveglia lentamente.\n\nPoi mangia."
    for name, more in (("looked at", ["--look"]), ("written", [])):
        _c, said = run(write(t, "p.txt", cut), "--lang", "it", "--book", d, "--chapter", "last", *more)
        t.eq(["starts with a lowercase letter" in said, "ends without a full stop" in said], [True, True], name + ": both sides of the cut are said")
    _c, said = run(write(t, "q.txt", "Poi mangia.\n"), "--lang", "it", "--book", making(t, {1: 1}))
    t.lacks(said, "warning", "one that begins after a sentence's end has nothing to say")
