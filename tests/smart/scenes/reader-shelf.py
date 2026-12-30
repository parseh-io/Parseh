# SPDX-License-Identifier: GPL-3.0-or-later
"""The shelf the readers' tests share: tests/vocab_harness.py's tree (a mini book of every language, the English one with its
recording; the three-chapter Persian and English books; the videos) and, beside it,
  cloud-en        the English book, its first chunk glossed by nobody
  lazy-fa, -ar    three chapters, the second and third fetched when they are wanted
  ruby-ja, -zh    a line whose chunks have a reading over their words, and one that has none
  old-fa, old-en  readers BUILT BEFORE a0.5.0, by a0.4.4's own builder, which nothing rebuilds (old-fa is later_harness's)
A book is opened by its scene: reader/<name>, reader/app/<name> in the app mode."""
import contextlib
import io
import json
import os
import shutil
from pathlib import Path

import inproc
from scene import scene, shelf

ROOT = Path(__file__).resolve().parents[3]
RUN = inproc.run_python                    # Parseh's own, before a harness the shelf is made with puts a second program in its place

RUBY = {"ruby-ja": ("japanese", "mini-ja", r"""
\parnum{1.11}
\begin{frank}
\chrw{}{山へ}{やまへ}{yama e}{\dw{山}{yama} hill}{to the hill}{山(やま) へ}
\chr{}{おじいさんは}{おじいさんは}{ojiisan wa}{}{the old man}
\chrw{}{柴刈りに}{しばかりに}{shibakari ni}{\dw{柴刈り}{shibakari} gathering firewood}{to gather firewood}{柴刈り(しばかり) に}
\chrw{}{行きました。}{いきました}{ikimashita.}{}{went.}{行きました(いきました) 。}
\chrw{}{川へ}{かわへ}{kawa e}{\dw{川}{kawa} river}{to the river}{川(かわ) へ}
\chrw{}{洗濯に}{せんたくに}{sentaku ni}{\dw{洗濯}{sentaku} washing}{to do the washing}{洗濯(せんたく) に}
\end{frank}
"""), "ruby-zh": ("chinese", "mini-zh", r"""
\parnum{1.11}
\begin{frank}
\chw{}{我们的村子}{wǒmen de cūnzi}{\dw{村子}{cūnzi} village}{our village}{我们(wǒmen) 的(de) 村子(cūnzi)}
\ch{}{很小}{hěn xiǎo}{}{is very small}
\chw{}{早上}{zǎoshang}{\dw{早上}{zǎoshang} morning}{in the morning}{早上(zǎoshang)}
\end{frank}
""")}
PATHS = {"lazy-fa": "persian", "lazy-ar": "arabic", "ruby-ja": "japanese", "ruby-zh": "chinese", "cloud-en": "english", "old-fa": "persian", "old-en": "english"}


def fixture(folder, slug):
    from fn import ROOT
    return ROOT / "tests/fixtures/books" / folder / slug


def edited(tree, folder, slug, source, change):
    """The fixture book `source` as another book, its first chapter changed, built."""
    import mobile_harness
    d = tree / "root/books" / folder / slug
    shutil.copytree(fixture(folder, source), d, ignore=shutil.ignore_patterns("reader", ".reader-key", "audio"))
    change(d)
    mobile_harness.built_reader(d)
    return d


def once(text, was, now):
    if text.count(was) != 1:
        raise ValueError("not once in the fixture book: %s" % was)
    return text.replace(was, now)


def bare_chunk(d):
    ch = d / "ch1.tex"
    ch.write_text(once(ch.read_text(encoding="utf-8"), r"\ch{}{The old man}{ðə oʊld mæn}{\dw{old}{oʊld} having lived a long time}{the old man}",
                       r"\ch{}{The old man}{}{}{}"), encoding="utf-8")


def three_chapters(d):
    import books
    native = books.Book(str(d)).lang.to_native_digits
    ch1 = (d / "ch1.tex").read_text(encoding="utf-8")
    for n in "23":
        (d / ("ch%s.tex" % n)).write_text(once(ch1, "\\chapopen{%s}" % native("1"), "\\chapopen{%s}" % native(n))
                                          .replace("\\parstart{%s." % native("1"), "\\parstart{%s." % native(n)), encoding="utf-8")
    m = d / "main.tex"
    m.write_text(once(m.read_text(encoding="utf-8"), "\\input{ch1.tex}", "\\input{ch1.tex}\n\\input{ch2.tex}\n\\input{ch3.tex}"), encoding="utf-8")


def with_line(line):
    def change(d):
        ch = d / "ch1.tex"
        t = ch.read_text(encoding="utf-8")
        i = t.rindex("\\chapend")
        ch.write_text(t[:i] + line + "\n" + t[i:], encoding="utf-8")
    return change


def old_reader(tree):
    """The narrated English book with the reader a0.4.4 built for it (tests/fixtures/old-readers/)."""
    import gzip
    from fn import ROOT
    dst = tree / "root/books/english/old-en"
    shutil.copytree(tree / "root/books/english/mini-en", dst, ignore=shutil.ignore_patterns("reader", ".reader-key"))
    d = json.loads((dst / "book.json").read_text(encoding="utf-8"))
    d["slug"] = "old-en"
    (dst / "book.json").write_text(json.dumps(d), encoding="utf-8")
    (dst / "reader").mkdir()
    (dst / "reader/index.html").write_bytes(gzip.decompress((ROOT / "tests/fixtures/old-readers/old-en.html.gz").read_bytes()))


@shelf("readers")
def tree(tree):
    import vocab_harness
    with contextlib.redirect_stdout(io.StringIO()) as said:
        vocab_harness.build(tree)
    edited(tree, "english", "cloud-en", "mini-en", bare_chunk)
    edited(tree, "persian", "lazy-fa", "mini-fa", three_chapters)
    edited(tree, "arabic", "lazy-ar", "mini-ar", three_chapters)
    for slug, (folder, source, line) in RUBY.items():
        edited(tree, folder, slug, source, with_line(line))
    old_reader(tree)
    made = json.loads(said.getvalue().strip().splitlines()[-1])
    made["readers"].update({k: "/books/%s/%s/reader/" % (v, k) for k, v in PATHS.items()})
    made["added"] = added()
    made["readers"].update({"multi-fa": made["multi_fa"], "multi-en": made["multi_en"]})
    (tree / "seeded.json").write_text(json.dumps(made), encoding="utf-8")


def built_here():
    """A door that writes a book builds its reader again: by Parseh's own way where there is no second Python (lib/inproc.py).  The tree's
    lib/ is a link to the checkout's, so the way up that tex2html writes is the hub's own here, as tests/mobile_harness.py built_reader has it."""
    def run(script, args=(), cwd=None, **kw):
        r = RUN(script, args, cwd=cwd, **kw)
        if str(script).endswith("tex2html.py"):             # the book it is told, or the one it is run in
            at_the_hub(Path(str(args[list(args).index("--book") + 1] if "--book" in args else cwd)) / "reader")
        return r
    inproc.way, inproc.run_python = (lambda: "here"), run
    import scratch                          # as serve.py main() does before it serves: lib/make_index.py, run in this program, takes the checkout otherwise
    scratch.ROOT = scratch.root()


def shelf_of(s):
    """The books the door's pages list are the tree's: lib/books.py names its folder as it is read, before the tree is there."""
    import books
    import newbook
    books.all_books.__defaults__, newbook.ROOT = (str(s.tree / "root/books"), None), str(s.tree / "root")


def at_the_hub(out):
    up = os.path.relpath(ROOT, out).replace(os.sep, "/") + "/"
    for p in out.glob("*.html"):
        text = p.read_text(encoding="utf-8")
        if up in text:
            p.write_text(text.replace(up, "/"), encoding="utf-8")


def book(code):
    import languages
    for app in (False, True):
        @scene("reader/" + ("app/" if app else "") + code, shelf="readers")
        def go(s, app=app):
            s.door(app=app)
            built_here()
            path = s.note("path", s.made()["readers"][code])
            s.note("lang", languages.get(code.split("-")[-1]).as_json())
            s.opens(path)


for _code in ("ar", "ca", "de", "en", "es", "fa", "fr", "hi", "it", "ja", "tr", "zh", *PATHS, "multi-fa", "multi-en"):
    book(_code)


def text_of(t, name):
    """The reader's page as it was built, from the function test's own copy of the shelf."""
    made = json.loads((t.tmp / "seeded.json").read_text(encoding="utf-8"))
    return (t.tmp / "root" / made["readers"][name].strip("/") / "index.html").read_text(encoding="utf-8")


# ---------------------------------------------------------------- languages a person might add, as lib/newlang.py writes them
NEW = [("qx", "Testish", ["--script", "cjk", "--words", "--vertical", "--translit-label", "pinyin"]), ("qy", "Testy", []),
       ("qz", "Arabish", ["--script", "arabic", "--strip", "\\u064B-\\u0652"]),
       ("qr", "Readish", ["--script", "cjk", "--words", "--reading", "--reading-label", "kana", "--vertical", "--vocal-label", "with furigana"]),
       ("qm", "Markish", ["--script", "other", "--chars", "\\u0370-\\u03FF", "--strip", "\\u0300-\\u036F"]),
       ("qa", "Fontish", ["--script", "arabic", "--alt-font", "Foo Bar", "--alt-key", "nastaliq"])]


def added():
    """[(code, the registry's row newlang writes for it)]"""
    import newlang
    newlang.js_regex = lambda _chars: (True, "", "")     # whether a browser takes the characters: not a name
    out = []
    for code, name, more in NEW:
        with contextlib.redirect_stdout(io.StringIO()) as said:
            newlang.main([code, "--name", name, "--native", name, *more, "--dry-run"])
        text = said.getvalue()
        out.append((code, json.loads(text[text.index("\n{") + 1:text.index("\n--dry-run")])[code]))
    return out


@scene("reader/levels", shelf="readers")
def levels(s):
    """A reader, and every language's record as a reader of before a0.5.0 carried it: with no name for a level."""
    import languages
    from fn import ROOT
    s.door()
    rows = [(k, v) for k, v in json.loads((ROOT / "lib/languages.json").read_text(encoding="utf-8")).items() if not k.startswith("_")]
    out = []
    for code, row in rows + s.made()["added"]:
        lang = languages.Lang(code, dict(row)).as_json()
        lang["passes"] = [{k: v for k, v in p.items() if k != "name"} for p in lang["passes"]]
        out.append({"code": code, "lang": lang, "rule": [languages.default_level_name(row, p) for p in row["passes"]], "written": [p["name"] for p in row["passes"]]})
    s.note("levels", out)
    s.opens(s.made()["readers"]["en"])


# ---------------------------------------------------------------- what the toolbox keeps for the person, set before the page comes
def prefer(s, **settings):
    s.doors.post("/__prefs", {"by": "another device", "settings": {k.replace("__", ":"): {"v": v, "at": 1700000000} for k, v in settings.items()}})


@scene("reader/en, set up elsewhere", shelf="readers")
def elsewhere(s):
    s.door()
    prefer(s, bk_rate="1.5", bk_skip="15", bk_gap="2", bk_stopbnd="1", bk_cont="0", parseh_theme="sepia", bk_lvl__en__vocal="Plainer")
    s.opens(s.made()["readers"]["en"])


@elsewhere.later("renamed again on the other device")
def renamed(s):
    s.doors.post("/__prefs", {"by": "another device", "settings": {"bk_lvl:en:vocal": {"v": "Again", "at": 1800000000}}})
