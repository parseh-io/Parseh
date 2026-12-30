# SPDX-License-Identifier: GPL-3.0-or-later
"""A BOOK WHOSE CHUNKS SAY WHERE THEIR WORDS ARE (docs: the word line, lib/wordline.py): the Japanese and the Chinese book of tests/fixtures with a line on some
chunks, one of them written by hand and wrong; small dictionaries of both, six sentences with 二人, and an analyzer that proposes one line."""

from scene import LOADED, scene, shelf

LINES = {"ja": {6: "山(やま) へ 柴刈り(しばかり) に 、", 8: "川(かわ) へ 洗濯(せんたく) に", 11: "川(かわ) で 洗濯(せんたく) を", 12: "して いる と 、", 24: "二人(ふたり) は"},
         "zh": {0: "从前(cóngqián) ，", 1: "山(shān) 下(xià)", 2: "有(yǒu) 一个(yí ge) 小(xiǎo) 村子(cūnzi) 。"}}
WRONG = (17, "家(いえ) を")              # not 家に: the chunk is drawn as if it had none
BOOKS = {"ja": ("japanese", "mini-ja"), "zh": ("chinese", "mini-zh")}
DICTS = {"ja": [("二人", "futari", "noun", "two people"), ("友達", "tomodachi", "noun", "friend")], "zh": [("山", "shān", "noun", "mountain")]}
CASES = [("ja", "山へ柴刈りに、", "山(やま) へ 柴刈り(しばかり) に 、"), ("ja", "私は 本を", "私(わたし) は 本(ほん) を"), ("ja", "(注)", "((注))"), ("ja", "𠮷野家", "𠮷(よし) 野家(のや)"),
         ("ja", 'A&B<山>"', 'A&B<山>"(やま)'), ("ja", "山　へ", "山(やま) へ"), ("ja", "山へ", "山(やま)"), ("ja", "山(", "山((")]


def lined(code):
    def change(d):
        import texwrite
        ch = d / "ch1.tex"
        for n, line in LINES[code].items():
            r = texwrite.edit_chunk(str(ch), n, {"words": line})
            if r["macro"] not in ("chw", "chrw") or r["warnings"]:
                raise ValueError(r)
        if code == "ja":
            old = r"\chr{}{家に}{いえに}{ie ni}{\dw{家}{ie} house, home}{home}"
            ch.write_text(LOADED["reader-shelf"].once(ch.read_text(encoding="utf-8"), old, r"\chrw" + old[4:] + "{%s}" % WRONG[1]), encoding="utf-8")
    return change


@shelf("word lines")
def tree(tree):
    import corpus
    import lookup
    for d in ("dict", "corpus"):
        (tree / d).mkdir(parents=True, exist_ok=True)
    (tree / "root").mkdir(exist_ok=True)
    for code, (folder, slug) in BOOKS.items():
        LOADED["reader-shelf"].edited(tree, folder, slug, slug, lined(code))
    for code, rows in DICTS.items():
        c = lookup.create(str(tree / "dict" / (code + ".db")))
        for i, (head, reading, pos, sense) in enumerate(rows, 1):
            c.execute("INSERT INTO entry (id, headword, translit, pos, sense) VALUES (?,?,?,?,?)", (i, head, reading, pos, sense))
            c.execute("INSERT INTO form (form, entry_id, note) VALUES (?,?,'')", (head, i))
        c.executemany("INSERT INTO meta (key, value) VALUES (?,?)", [("lang", code), ("source", "a test dictionary"), ("licence", "none")])
        c.commit()
        c.close()
    c = corpus.create(str(tree / "corpus" / "ja-en.db"))
    for i in range(1, 7):
        c.execute("INSERT INTO pair (id, src, dst) VALUES (?,?,?)", (i, "二人は友達です%s。" % ("ね" * i), "The two are friends, %d." % i))
        c.executemany("INSERT INTO tok (word, pair_id) VALUES (?,?)", [("二人", i), ("友達", i)])
    c.executemany("INSERT INTO df (word, n) VALUES (?,?)", [("二人", 6), ("友達", 6)])
    c.executemany("INSERT INTO meta (key, value) VALUES (?,?)", [("source", "Tatoeba"), ("lang", "ja"), ("gloss", "en"), ("pairs", "100000")])      # (a word is offered sentences where it is rare)
    c.commit()
    c.close()


def book(code):
    @scene("word lines/" + code, shelf="word lines")
    def _(s):
        s.door()
        LOADED["reader-shelf"].built_here()
        import tex2html
        import words
        words.available = lambda _code: True
        words.propose = lambda text, lang, reading="": [("山", "さん"), ("へ", ""), ("柴刈り", "しばかり"), ("に", ""), ("、", "")] if text == "山へ柴刈りに、" else []
        if code == "ja":
            tex2html.set_lang("ja")
            s.note("cases", [[text, line, tex2html.worded(text, line)] for _c, text, line in CASES])
        s.note("lines", {str(n): v for n, v in LINES[code].items()})
        folder, slug = BOOKS[code]
        s.note("path", s.opens("/books/%s/%s/reader/" % (folder, slug)) or "/books/%s/%s/reader/" % (folder, slug))

    @_.later("the book's own text")
    def _text(s):
        folder, slug = BOOKS[code]
        return (s.tree / "root/books" / folder / slug / "ch1.tex").read_text(encoding="utf-8")
    return _


for _c in BOOKS:
    book(_c)
