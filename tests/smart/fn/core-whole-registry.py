# SPDX-License-Identifier: GPL-3.0-or-later
"""The languages, as the registry lists them; the light and the dark theme, one set of colours; the reading place, kept; every id a page's script asks for is in the page.
(The old sweep's section, as it stood: tests/smart/whole.py.)"""
import glob
import os
import re
import shutil
import sys
import tempfile

import whole as W
from fn import test
from whole import bad, check, FIX, LIB, ROOT, run, STUDIO, YT_LIB


def test_theme():
    """The one theme preference: the button cycles three palettes, the sepia
    one is defined, and nothing dark reaches a page wearing it."""
    css = open(os.path.join(LIB, "parseh.css"), encoding="utf-8").read()
    js = open(os.path.join(LIB, "parseh.js"), encoding="utf-8").read()
    check("var ORDER = ['light', 'dark', 'sepia'];" in js,
          "the button cycles light / dark / sepia")
    check(":root[data-theme=sepia]{" in css,
          "lib/parseh.css defines the sepia palette")
    # sepia is a paper: it restates the ground and the ink, and leaves the
    # accent, the danger red and the good/warn pair to the light theme
    m = re.search(r":root\[data-theme=sepia\]\{(.*?)\}", css, re.S)
    body = m.group(1) if m else ""
    for tok in ("--bg", "--card", "--ink", "--dim", "--faint", "--rule", "--hl", "--boxbg"):
        check(tok + ":" in body, "sepia restates %s" % tok, body[:200])
    for tok in ("--accent", "--danger", "--ok:", "--warn"):
        check(tok not in body, "sepia leaves %s to the light theme" % tok.rstrip(":"))
    # a dark rule guarded only against [data-theme=light] would still catch
    # sepia, and the page would come out half dark
    import tex2html
    mcss = open(os.path.join(LIB, "mobile.css"), encoding="utf-8").read()
    for name, src in (("lib/parseh.css", css), ("lib/mobile.css", mcss),
                      ("the reader's sheet", tex2html.CSS)):
        bad = [ln.strip() for ln in src.splitlines()
               if "data-theme=light]" in ln and "data-theme=sepia]" not in ln]
        check(not bad, "%s: every dark rule excludes sepia too" % name, " | ".join(bad)[:300])
    # the studio's sheet has the same three, and follows the shared choice
    app_js = open(os.path.join(STUDIO, "app", "static", "app.js"), encoding="utf-8").read()
    # the sheet and the chrome: /studio/static/app.css answers with both,
    # and since the split (2026-09-23) the disk holds them apart
    app_css = "".join(open(os.path.join(STUDIO, "app", "static", n), encoding="utf-8").read()
                      for n in ("sheet.css", "app.css"))
    check('body[data-theme="sepia"]' in app_css, "the studio still has its sepia sheet")
    check('s === "sepia"' in app_js or 's === "dark" || s === "sepia"' in app_js,
          "the studio's sheet follows the shared theme into sepia")


def _ids_referenced(js):
    ids = set()
    # '#id' selectors, and getElementById('id'); a tag selector ('header',
    # 'rt') is not an id and is left alone.  q() and qa() are lib/words.js's
    # names for querySelector(All), as $ and $$ are the others'
    for m in re.finditer(r"""(?:\$|querySelector|\$\$|\bqa?)\(\s*['"]#([A-Za-z][\w-]*)['"]""", js):
        ids.add(m.group(1))
    for m in re.finditer(r"""getElementById\(\s*['"]([A-Za-z][\w-]*)['"]""", js):
        ids.add(m.group(1))
    return ids


def _ids_defined(*sources):
    ids = set()
    for src in sources:
        for m in re.finditer(r"""\bid\s*=\s*['"]([A-Za-z][\w-]*)['"]""", src):
            ids.add(m.group(1))
        for m in re.finditer(r"""\.id\s*=\s*['"]([A-Za-z][\w-]*)['"]""", src):
            ids.add(m.group(1))
    return ids


class _AsTheAppServesIt:
    """WHAT THE SERVER WRITES INTO A PAGE IN THE APP MODE, for the dom-id check.

    lib/lastknown.py's tag() is an element of the page (`<script type="application/json"
    id="parseh-last-known">`) that no template holds: the server writes it in, in the app mode and once an answer
    has been kept (a0.8.0), and decks.js, lib/appsettings.js, lib/words.js and lib/shelfcounts.js read it.  So the
    pages whose scripts read it are rendered here by the server's own functions, in the app mode, with one answer
    kept for every key they carry, and the check asks of THAT page: a page that stopped writing the element (its
    `%(lastknown)s` gone, deckroutes' with_last_known no longer called) is a missing id, as it should be.  Off the
    app mode the element is absent and every reader is guarded for it.

    Inside: appmode.on() is true, and prefs.STORE (the root lib/synclog.py and lib/lastknown.py fall back to),
    synclog.HOME and lastknown.STORE point at a temporary tree, removed with everything put back on the way out."""

    KEYS = ("decks-list", "settings-summary", "settings-holds", "hub-counts", "words-overview")

    def __enter__(self):
        from unittest import mock
        import appmode
        import deckroutes
        import lastknown
        import prefs
        import synclog
        self.dir = tempfile.mkdtemp(prefix="smoke-lastknown-")
        self.was = (prefs.STORE, synclog.HOME, lastknown.STORE, dict(deckroutes._LAST_KNOWN))
        prefs.STORE = os.path.join(self.dir, "prefs.json")
        synclog.HOME = os.path.join(self.dir, "sync")
        lastknown.STORE = os.path.join(self.dir, "lastknown.json")
        lastknown.reset()
        self.on = mock.patch.object(appmode, "on", return_value=True)
        self.on.start()
        deckroutes.set_last_known(lastknown.remember, lastknown.tag)     # as serve.py registers them
        return self

    def keep(self, *keys):
        import lastknown
        for k in keys:
            lastknown.remember(k, {"kept": k})

    def __exit__(self, *exc):
        import deckroutes
        import lastknown
        import prefs
        import synclog
        self.on.stop()
        prefs.STORE, synclog.HOME, lastknown.STORE, kept = self.was
        deckroutes._LAST_KNOWN.clear()
        deckroutes._LAST_KNOWN.update(kept)
        lastknown.reset()
        shutil.rmtree(self.dir, ignore_errors=True)
        return False


def test_reading_place():
    """The mark on a subparagraph moves whether or not there is a narration.

    A string check, because it is the only kind this suite can make about a
    page's behaviour without a browser -- and this is a bug it could not
    otherwise catch, having been exactly that: `playSub` returned before it
    highlighted when the subparagraph had no time, and the click handler
    skipped a subparagraph marked `noaudio`, so in a book nobody had recorded
    -- which is every book on its first day -- the reading place could not be
    moved by any means at all.  Both are named here so that a rewrite that
    puts either back says so.
    """
    import tex2html
    js, css = tex2html.JS, tex2html.CSS
    check("if (t[0] == null) { previewing = false" in js,
          "playSub selects first and only then asks whether there is audio")
    check("sub.classList.contains('noaudio')" not in js,
          "a click selects the subparagraph it lands in, timed or not")
    check("function nextStop(" in js and "nextStop(cur + 1, 1)" in js,
          "the arrows walk the text where nothing ahead is timed")
    check(".sub.noaudio{cursor:default}" not in css,
          "an untimed subparagraph still looks like something to click")
    # the reader's own state is the reader's, and this book's is this book's
    check("const MINE = (k) => 'bk_' + k + ':' + location.pathname;" in js,
          "where you are and the unsaved times are filed per book")
    for k in ("'bk_pos'", "'bk_edits'", "'bk_at'"):
        check(k not in js, "nothing is stored under the shared name %s" % k)


def test_dom():
    """Every element id a page script asks for by '#id' / getElementById
    exists in the page it runs in (or is made by the script itself)."""
    import tex2html
    import ytpages
    pairs = []
    # THE PAGE THIS tex2html.py BUILDS, and not whatever an earlier run left
    # in the fixture's reader/: that is built by a later section, so every id
    # a change to the script added read as missing -- from a page built before
    # the change -- until the run after.  A copy is built here, now.
    with tempfile.TemporaryDirectory() as td:
        book = os.path.join(td, "mini-ja")
        shutil.copytree(os.path.join(FIX, "books", "japanese", "mini-ja"), book,
                        ignore=shutil.ignore_patterns("reader", ".reader-key"))
        rc, out = run([sys.executable, os.path.join(LIB, "tex2html.py"), "--book", book], cwd=book)
        reader = os.path.join(book, "reader", "index.html")
        if rc == 0 and os.path.exists(reader):
            html = open(reader, encoding="utf-8").read()
            pairs.append(("reader page (mini-ja)", tex2html.JS, html))
        else:
            bad("reader page (mini-ja): built for its ids", out[-400:])
    player = open(os.path.join(YT_LIB, "player.html"), encoding="utf-8").read()
    pairs.append(("player page", open(os.path.join(YT_LIB, "player.js"), encoding="utf-8").read(), player))
    tpl = os.path.join(STUDIO, "app", "templates")
    studio_html = "".join(open(os.path.join(tpl, n), encoding="utf-8").read()
                          for n in ("index.html", "doc.html", "edit.html", "prompt.html"))
    pairs.append(("studio pages (all templates)", open(os.path.join(STUDIO, "app", "static", "app.js"),
                                                       encoding="utf-8").read(), studio_html))
    # the exercise decks' four pages share decks.js, as the studio's share app.js
    deck_pages = [os.path.join(tpl, n) for n in ("decks.html", "deck.html", "study.html", "cram.html")]
    decks_js = os.path.join(STUDIO, "app", "static", "decks.js")
    missing = [os.path.relpath(p, ROOT) for p in deck_pages + [decks_js] if not os.path.isfile(p)]
    if missing:
        bad("exercise deck pages: every id decks.js asks for exists", "missing " + ", ".join(missing))
    # THE PAGES THAT READ WHAT THE LAST LAUNCH KNEW (a0.8.0), as the app mode serves them (_AsTheAppServesIt): the
    # decks page through deckroutes.with_last_known, Settings, the Words door's pages and the hub through their own
    # page functions.  None of them is asked of its template alone, where the element never is
    server_pages = []
    try:
        if ROOT not in sys.path:
            sys.path.insert(0, ROOT)
        import serve                    # imported before the stores are moved, which it may read as it loads
        with _AsTheAppServesIt() as app:
            import appsettings
            import deckroutes
            import wordspage
            import wordstore
            app.keep(*app.KEYS)
            app.keep("words-state:" + wordstore.pair_name("ja", "en"))
            if not missing:
                html = "".join(deckroutes.with_last_known(open(p, encoding="utf-8").read()) if p.endswith("decks.html")
                               else open(p, encoding="utf-8").read() for p in deck_pages)
                pairs.append(("exercise deck pages (decks, deck, study, cram; the app mode)",
                              open(decks_js, encoding="utf-8").read(), html))
            server_pages.append(("Settings page (the app mode)", "appsettings.js", appsettings.page("")))
            server_pages.append(("Words pages (door, pair, study; the app mode)", "words.js",
                                 wordspage.door_page() + wordspage.pair_page("ja", "en")
                                 + wordspage.study_page("ja", "en")))
            server_pages.append(("hub (the app mode)", "shelfcounts.js", serve.hub_page()))
    except Exception as e:                                          # noqa: BLE001
        bad("the pages as the app mode serves them: rendered for their ids", "%s: %s" % (type(e).__name__, e))
    for name, js, html in server_pages:
        pairs.append((name, open(os.path.join(LIB, js), encoding="utf-8").read(), html))
    pairs.append(("youtube add page", ytpages.ADD_PAGE_JS, ytpages.add_page()))
    for name, js, html in pairs:
        missing = sorted(_ids_referenced(js) - _ids_defined(html, js))
        check(not missing, "%s: every id the script asks for exists" % name, ", ".join(missing))


def test_registry():
    import languages
    # the four the toolbox was built for lead, in registry order; a language
    # added later sits after them and must not fail this run (lib/newlang.py
    # --check is what proves the registry itself is sound, below)
    codes = list(languages.LANGS)
    check(codes[:4] == ["fa", "ar", "it", "ja"],
          "the original four languages, in registry order (%d in all)" % len(codes),
          ", ".join(codes))
    check(languages.get("ja").reading and languages.get("ja").vertical, "Japanese has a reading and a vertical pass")
    check(languages.get("it").run_re is None, "Italian has no script detection")
    check(languages.get("fa").strip("دَر") == "در", "Persian strips harakat")
    css = languages.css()
    check("--tl-font-ja" in css and "[data-lang=ar]" in css, "langs.css carries every language")
    check('data-lang="ja"' in languages.chips_html({"ja": 1}), "chip row marks chips with data-lang")
    # The \vb line teaches grammar, and it is written twice: lib/lang/<code>.tex
    # prints \FrankVbPres / \FrankVbPast in the PDF, the registry hands the same
    # pair to the reader.  A book whose two halves disagree teaches two
    # grammars, so the labels the reader renders are compared here with the
    # ones its own .tex sets, for every language and not only the ones with a
    # fixture (docs/languages.md section 12).
    import newlang
    import texparse as T
    drift = []
    for code in languages.CODES:
        printed = [txt.replace("\u00b7", "").strip() for kind, txt
                   in T.parse_voc("\\vb{a}{}{b}{}{c}{}{}", code) if kind == "txt"]
        if printed != list(newlang.tex_vb_labels(code)):
            drift.append("%s: the reader prints %s, lib/lang/%s.tex sets %s"
                         % (code, printed, code, list(newlang.tex_vb_labels(code))))
    check(not drift, "every language's reader prints the \\vb labels its .tex sets "
                     "(%s)" % ", ".join("%s %s/%s" % ((c,) + newlang.tex_vb_labels(c))
                                        for c in languages.CODES),
          "; ".join(drift))
    # AND BOTH HALVES SAY WHAT WAS DECIDED.  The drift test above holds the
    # two to each other, which a change made to both at once passes: Turkish
    # printed `stem` where its second form is now the -iyor present, Spanish
    # `past` over a slot that is now the third-person preterite, and Chinese
    # pres./past over a verb that has neither.  A language added later is
    # not in this table and is not asked (lib/newlang.py --check is).
    VB_LABELS = {"fa": ("pres.", "past"), "ar": ("impf.", "masdar"),
                 "it": ("pres.", "p.p."), "ja": ("stem", "-te"),
                 "fr": ("pres.", "p.p."), "de": ("pret.", "p.p."),
                 "tr": ("pres.", "aor."), "en": ("past", "p.p."),
                 "hi": ("stem", "perf."), "es": ("pres.", "pret."),
                 "zh": ("split", "can't")}
    off = ["%s: registry %s, .tex %s, want %s"
           % (c, tuple(languages.get(c).vb_labels), newlang.tex_vb_labels(c), want)
           for c, want in VB_LABELS.items() if c in languages.CODES
           and (tuple(languages.get(c).vb_labels) != want
                or tuple(newlang.tex_vb_labels(c)) != want)]
    check(not off, "the \\vb labels are the settled ones, in the registry and in "
                   "every .tex (tr pres./aor., es pres./pret., zh split/can't)",
          "; ".join(off))
    # WHAT THE THREE FORMS ARE, in words, for the chunk editor's \vb button:
    # it said "infinitive, pres. stem, past stem" in every book, which is
    # Persian's \vb and nobody else's.  Read from the registry's own file, so
    # the default languages.py fills in for a row without one cannot pass
    # for a row that has it.  Both of the registry's files, as languages.py
    # reads them: a language added on this machine is in config/languages.json.
    raw = languages.read_rows()[0]
    forms_off = [c for c in languages.CODES
                 if not (isinstance((raw.get(c) or {}).get("vb_forms"), list)
                         and len(raw[c]["vb_forms"]) == 3
                         and all(isinstance(s, str) and s.strip()
                                 for s in raw[c]["vb_forms"]))]
    check(not forms_off, "every language names the three forms of its \\vb "
                         "(vb_forms: three words each, %d languages)"
                         % len(languages.CODES), ", ".join(forms_off))
    check(all(languages.get(c).as_json().get("vb_forms") == raw[c]["vb_forms"]
              for c in languages.CODES if c not in forms_off),
          "and the page each reader embeds carries them (as_json)")
    # THE LEVELS' NAMES (a0.5.0): every pass of every language carries the word
    # its button wears, 1 to 12 characters and no two alike in a language, and
    # the page each reader embeds carries them; the settled ones are pinned
    # for the languages Parseh ships (a language added later is asked only for
    # a valid name -- tests/test_level_names.py holds the table, the refusals
    # and the rule that names a new language's passes)
    LEVELS = {"fa": "With vowels/Chunks/Plain/Nastaliq", "ar": "With vowels/Chunks/Plain",
              "ja": "Furigana/Kana only/Chunks/Plain/Vertical",
              "zh": "Pinyin/Pinyin only/Chunks/Plain/Vertical"}
    LEVELS.update({c: "Sentence/Chunks" for c in ("it", "fr", "de", "tr", "en", "hi", "es")})
    unnamed = [c for c in languages.CODES
               if languages.level_name_problems(languages.get(c).passes)
               or [p.get("name") for p in languages.get(c).as_json()["passes"]]
               != [p["name"] for p in languages.get(c).passes]]
    check(not unnamed, "every language's passes carry a valid name (%d languages)"
                       % len(languages.CODES), ", ".join(unnamed))
    off = ["%s: %s" % (c, "/".join(p["name"] for p in languages.get(c).passes))
           for c, want in LEVELS.items() if c in languages.CODES
           and "/".join(p["name"] for p in languages.get(c).passes) != want]
    check(not off, "the levels are named as the owner settled (fa With vowels/Chunks/Plain/"
                   "Nastaliq, ja Furigana/Kana only/..., zh Pinyin/Pinyin only/..., "
                   "the rest Sentence/Chunks)", "; ".join(off))
    import tex2html
    was_lang = tex2html.LANG
    try:
        tex2html.set_lang("ja")
        sheet = tex2html.chunk_editor("")
    finally:
        tex2html.LANG = was_lang
    check("dictionary form · -masu stem · -te form" in sheet,
          "the book's \\vb button says its own language's three forms "
          "(Japanese: dictionary form · -masu stem · -te form)")
    # A VIDEO'S ARABIC IS WRITTEN AS ITS CAPTIONS ARE, without the harakat,
    # while the book's \vb keeps every mark; no other language asks.
    bare = sorted(c for c in languages.CODES if languages.get(c).vb_video_bare)
    check(bare == (["ar"] if "ar" in languages.CODES else []),
          "a video's \\vb line is written bare for Arabic and for nobody else "
          "(vb_video_bare)", repr(bare))
    # the other half of "did I forget something" when a language is added:
    # every registry entry's files, folders, fonts, ids and character class
    with W.no_programs():             # its fonts and its regexes by the real programs: journey/core-programs.mjs
        rc, out = run([sys.executable, os.path.join(LIB, "newlang.py"), "--check"], cwd=ROOT)
    check(rc == 0, "lib/newlang.py --check finds no fault in the registry", out[-700:])


@test("every Python file is one Python reads")
def _(t):
    W.use(t)
    # lib/verbs/ is a package, one recipe per language: a recipe that does not compile costs its language every \vb and
    # says so only on the server's stderr, the first time somebody opens a verb
    files = []
    for pat in ("*.py", "lib/*.py", "lib/verbs/*.py", "youtube/lib/*.py", "markdown/app/*.py", "markdown/exlex/*.py", "tests/*.py",
                "tests/fixtures/anki/*.py"):
        files += glob.glob(os.path.join(ROOT, pat))
    wrong = []
    for f in files:
        try:
            compile(open(f, "rb").read(), f, "exec", dont_inherit=True)
        except (SyntaxError, ValueError) as e:
            wrong.append("%s: %s" % (f, e))
    check(len(files) > 100 and not wrong, "%d Python files compile" % len(files), "; ".join(wrong))


@test("the languages, as the registry lists them")
def _(t):
    W.use(t)
    test_registry()


@test("the light and the dark theme, one set of colours")
def _(t):
    W.use(t)
    test_theme()


@test("the reading place, kept")
def _(t):
    W.use(t)
    test_reading_place()


@test("every id a page's script asks for is in the page")
def _(t):
    W.use(t)
    test_dom()
