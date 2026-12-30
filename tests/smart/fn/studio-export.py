# SPDX-License-Identifier: GPL-3.0-or-later
"""A DOCUMENT, AND A DECK'S PICKED EXERCISES, AS ONE PAGE FOR A WEBSITE (markdown/app/webexport.py): what the file holds and
what it does not.  The files opened and answered: page/studio-export.mjs."""
import json
import os
import re
from pathlib import Path

import door
from fn import ROOT, test

door.paths()
STARTERS = ROOT / "markdown" / "exlex" / "starters"
ASSETS = STARTERS / "assets"
YOUTUBE = "https://www.youtube-nocookie.com/"


def media(path):
    f = ASSETS / path
    return f if f.is_file() else None


def shown(page):
    """The page less its styles and its scripts: what it shows."""
    s = re.sub(r"<style>.*?</style>", "", page, flags=re.S)
    return re.sub(r"<script\b[^>]*>.*?</script>", "", s, flags=re.S)


def data(page, name):
    return json.loads(re.search(r'<script id="%s" type="application/json">(.*?)</script>' % name, page, re.S).group(1))


def style(page):
    return re.search(r"<style>(.*?)</style>", page, re.S).group(1)


def rules(page):
    """What the page allows the browser to do (its Content-Security-Policy)."""
    said = re.search(r'http-equiv="Content-Security-Policy" content="([^"]*)"', page).group(1)
    return {p.split()[0]: p.split()[1:] for p in said.replace("&#x27;", "'").replace("&#39;", "'").split(";") if p.strip()}


def look(page):
    """The theme the page names on its body, the themes its Aa offers, and the one chosen there."""
    menu = re.search(r'<select id="xp-theme">(.*?)</select>', page, re.S).group(1)
    return [re.search(r'<body\b[^>]*data-theme="([^"]*)"', page).group(1), re.findall(r'value="([^"]+)"', menu), re.findall(r'value="([^"]+)" selected', menu)]


SEPIA = ["sepia", ["paper", "sepia", "dark"], ["sepia"]]


def foot(page):
    """What the page's foot says, and its links: (address, opens in a tab of its own and says nothing of where from)."""
    f = re.search(r'</main>.*<footer class="xp-foot">(.*?)</footer>', shown(page), re.S).group(1)
    return [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", f)).strip(),
            [[re.search(r'href="([^"]+)"', a).group(1), 'target="_blank"' in a and 'rel="noopener noreferrer"' in a] for a in re.findall(r"<a [^>]*>", f)]]


# written out: a page exported today carries these addresses for ever
FOOT = ["This page was exported from Parseh. Parseh on GitHub · Parseh’s guide",
        [["https://github.com/parseh-io/Parseh", True], ["https://parseh.io/guide", True]]]


def export(name, markdown, find=media):
    import webexport
    os.environ["PATH"] = ""                 # no program is started here: a clip is the whole recording and its stretch
    title = re.search(r"title: (.*)", markdown).group(1)
    return webexport.document_html(name + "-0a1b2c", {"title": title}, markdown, find)[1].decode("utf-8")


@test("every language's document, exported")
def _(t):
    import languages
    import webexport
    pages = {f.stem: export("starter-" + f.stem, f.read_text(encoding="utf-8")) for f in sorted(STARTERS.glob("*.md"))}
    t.eq(sorted(pages), sorted(languages.LANGS), "a document of every language is made a page")

    def wrong(check):
        return {code: w for code, page in pages.items() for w in [check(code, page)] if w}
    t.eq(wrong(lambda c, p: [] if p.startswith("<!DOCTYPE html>") and 'data-lang="%s"' % c in p and p.count('<article id="sheet"') == 1 else "no page of its language"), {},
         "each is one page, in its language")
    t.eq(wrong(lambda c, p: [k for k in ("default-src", "connect-src", "form-action", "worker-src") if rules(p).get(k) != ["'none'"]] +
                            ([] if rules(p).get("frame-src") == [YOUTUBE.rstrip("/")] or rules(p).get("frame-src") == [YOUTUBE] else [rules(p).get("frame-src")])), {},
         "each may ask nobody for anything, but YouTube for its player")
    t.eq(wrong(lambda c, p: [u[:60] for u in re.findall(r'src="([^"]+)"', shown(p)) if not u.startswith(("data:", YOUTUBE))] +
                            [a[:90] for a in re.findall(r"<(?!a )[^>]*href=\"(?!data:|#)[^>]*>", shown(p))] + re.findall(r'"/(?:static|media)/[^"]*"', shown(p))), {},
         "what each shows is inside it: no address of Parseh's, nor of anybody's but a link the author wrote")
    players = {c: re.findall(r"<iframe [^>]*>", shown(p)) for c, p in pages.items()}
    t.eq({c: [(YOUTUBE + "embed/" in i, re.findall(r'referrerpolicy="([^"]*)"', i)) for i in ps] for c, ps in players.items()},
         {c: [(True, ["strict-origin-when-cross-origin"])] * max(1, len(ps)) for c, ps in players.items()}, "YouTube's player is told which site it is on, or it plays nothing")
    t.eq(wrong(lambda c, p: '<meta name="referrer" content="no-referrer">' not in p), {}, "and nobody else is")
    t.eq({c: foot(p) for c, p in pages.items()}, {c: FOOT for c in pages}, "the foot of each says that it comes from Parseh, and leads to Parseh and its guide")
    t.eq({c: look(p) for c, p in pages.items()}, {c: SEPIA for c in pages}, "each opens on sepia, before any script of its own, and offers the three themes")
    t.eq(wrong(lambda c, p: [a for a in webexport.SOURCE_ATTRS if a + "=" in p] + [k for k in webexport.DROP_CLASSES if 'class="%s"' % k in shown(p)] + (["colophon"] if "colophon" in shown(p) else [])), {},
         "nothing of the studio's writing is in any: no source, no tool, no colophon")
    t.eq(wrong(lambda c, p: sorted(set(re.findall(r'data-media="([^"]+)"', shown(p))) ^ set(data(p, "parseh-media"))) or not data(p, "parseh-media") or
                            [k for k, v in data(p, "parseh-media").items() if not v.startswith("data:audio/")]), {}, "every recording played is carried, once")
    t.eq(wrong(lambda c, p: not re.search(r'<img [^>]*src="data:image/svg\+xml;base64,', shown(p))), {}, "and the pictures")
    fonts = {"fa": '"Vazirmatn"', "hi": '"Noto Serif Devanagari"'}
    t.eq(wrong(lambda c, p: [u for u in re.findall(r"url\((?!data:)[^)]*\)", style(p))] + ([] if 'font-family: "TeX Gyre Pagella"' in style(p) else ["no Latin face"]) +
                            ([] if fonts.get(c, "") in style(p) else ["no face of its own"]) + (["a Persian face"] if languages.get(c).script == "latin" and '"Vazirmatn"' in style(p) else [])), {},
         "the letters are inside it, its own script's and no other's")
    t.eq(wrong(lambda c, p: [k for k in ('class="xp-panel xp-contents"', 'class="xp-panel xp-glosses"', 'class="gl-table') if k not in shown(p)] + [k for k in ('data-tab="cards"', "gl-foot") if k in shown(p)]), {},
         "the contents and the glosses are panels, without the studio's drill")
    t.eq(wrong(lambda c, p: 'class="math' in p and "window.MathJax = {startup" not in p), {}, "a page with a formula brings what draws it")
    t.has(style(pages["fa"]), r".xp-unsaved {", "a word clicked says once that nothing is kept: the line has its look")


@test("a document that writes no notation shows none")
def _(t):
    page = export("secret", "---\ntitle: Secret source\nsubtitle: shown\nnote: shown too\ntarget: fa\nauthor-only: never shown\n---\n\n"
                  "Prose with [سلام]{tl color=red} inline.\n\n[کتاب خوبی است]{tl bg=blue}\n\n![a picture](images/starter-apple.svg){width=40 align=center}\n\n"
                  "![](audio/starter-chime.mp3){start=0 end=0.4}\n\n:::exercise single-choice\nprompt: Pick one\n- [x] [سلام]{tl}\n- [ ] [کتاب]{tl}\n:::\n\nA footnote[^1].\n\n[^1]: Its [خدا]{tl} body.\n")
    all_ = shown(page) + "".join(re.findall(r'type="application/json">(.*?)</script>', page, re.S))
    t.eq([m for m in ("{tl", "color=red", "bg=blue", ":::", "](images/", "](audio/", "{width=", "start=0 end", "[^1]", "author-only", "never shown", "- [x]", "prompt:") if m in all_], [], "nothing of the Markdown is on the page")
    t.eq([w for w in ("سلام", "Pick one", "shown too") if w not in shown(page)], [], "and its words are")
    plain = export("plain", "---\ntitle: Plain\ntarget: it\n---\n\nNo formula.\n")
    t.eq(["window.MathJax = {startup" in plain, len(plain) < 1500000], [False, True], "a page with no formula does not carry two megabytes to draw one")


@test("what a page for a website leaves behind")
def _(t):
    import htmlgen
    none = lambda _p: None
    page = export("links", "---\ntitle: Links\ntarget: it\n---\n\nSee [the other page](doc:Secret Other Doc) and [a site](https://example.org).\n", none)
    t.has(shown(page), '<span class="doclink-plain">the other page</span>', "a link to another document keeps its words")
    t.lacks(page, "Secret Other Doc", "and says no name of it")
    t.has(shown(page), re.compile(r'<a class="lnk" href="https://example.org"'), "a link to a website stays one")
    was = dict(htmlgen.LATEX)
    htmlgen.LATEX.update(draw=lambda tex, theme, **k: {"ok": True, "key": "d" * 64, "url": "/latex/%s.svg" % ("d" * 64), "w": 40, "h": 10}, draw_all=None)
    page = export("drawn", "---\ntitle: Drawn\ntarget: it\n---\n\n::::latex chemistry {caption=\"Water forms from *hydrogen*\"}\n\\ce{H2O}\n::::\n", none)
    htmlgen.LATEX.update(was)
    t.has(shown(page), re.compile(r"<figcaption[^>]*><span>Water forms from <em>hydrogen</em></span></figcaption>"), "a drawing's caption is on the page, in words")
    t.eq(["data-latex" in shown(page), "Water forms from *hydrogen*" in page, "\\ce{" in page], [False, False, False], "its LaTeX is not")
    both = "---\ntitle: Both\ntarget: en\n---\n\n:::exercise flashcard\ncard-type: vocab\ntarget: [clock]{tl}\nmeaning: a thing that tells the time\ndirection: both-repeat\n:::\n"
    page = export("both", both, none)
    t.eq(["ex-card-note" in htmlgen.render_document(both)["html"], 'class="ex-flashcard"' in page, "ex-card-note" in shown(page) or "both sides will be asked" in page], [True, True, False],
         "a card asked from both sides in a deck does not say so where there is no deck")
    page = export("gone", "---\ntitle: Gone\ntarget: it\n---\n\n![a cat](images/cat.png)\n", none)
    t.eq(["img-placeholder" in shown(page), 'src="images/' in shown(page)], [True, False], "a picture that is missing is said to be, and is asked of nobody")


@test("the recordings a page carries")
def _(t):
    import audiofile
    chime = (ASSETS / "audio" / "starter-chime.mp3").read_bytes()
    many = lambda n: export("many", "---\ntitle: Many\ntarget: it\n---\n\n" + "\n\n".join(["![](audio/starter-chime.mp3)"] * n))
    clip = "---\ntitle: Clip\ntarget: it\n---\n\n" + "![](audio/starter-chime.mp3){start=0 end=0.4}\n\n" * 2
    was = audiofile.have_ffmpeg, audiofile.extract
    audiofile.have_ffmpeg = lambda: False
    one, twenty, whole = many(1), many(20), export("clip", clip)
    t.eq([len(data(twenty, "parseh-media")), twenty.count('data-media="a0"')], [1, 20], "a recording played twenty times is carried once")
    t.ok(len(twenty) - len(one) < len(chime), "and the page is no longer for it", [len(one), len(twenty)])
    t.eq(['data-frag="#t=0,0.4"' in whole, 'data-cut="1"' in whole], [True, False], "where nothing can cut it, a clip is the whole recording and the stretch to play")
    asked = []

    def cut(path, start, end, out):
        asked.append([Path(path).name, start, end])
        Path(out + ".mp3").write_bytes(b"the stretch")
        return out + ".mp3"
    audiofile.have_ffmpeg, audiofile.extract = (lambda: True), cut
    page = export("clip", clip)
    audiofile.have_ffmpeg, audiofile.extract = was
    t.eq([asked, len(data(page, "parseh-media")), page.count('data-cut="1"')], [[["starter-chime.mp3", 0.0, 0.4]], 1, 2], "where it can, only the stretch is carried, cut once for the two places that play it")


@test("the page's own script")
def _(t):
    import webexport
    js = webexport._runtime()
    t.eq([n for n in ("function initDoc", "function initIndex", "function docColorApplier", "function docMarkApplier", "function bindImageLayout", "function api(", "fetch(", "XMLHttpRequest", "sendBeacon",
                      "document.cookie", "indexedDB", "serviceWorker", "window.localStorage", "window.sessionStorage", "__FOLD__") if n in js], [], "nothing in it saves, or asks")
    t.eq("</script" in webexport._script(False), False, "and nothing in it ends it too soon")


@test("the name of the file")
def _(t):
    import webexport
    said = webexport.disposition("تمرین-ها.html")
    t.has(said, "filename*=UTF-8''%D8%AA%D9%85%D8%B1%DB%8C%D9%86-%D9%87%D8%A7.html", "a name in any script is kept")
    t.has(said, re.compile(r'^attachment; filename="[\x20-\x7e]+"'), "with one an old browser can read")


@test("a document asked for as a page")
def _(t):
    d = t.door()
    md = (STARTERS / "fa.md").read_text(encoding="utf-8")
    one = d.post("/studio/api/docs", {"markdown": md}).json["meta"]["id"]
    kept = d.get("/studio/api/docs/" + one).json["markdown"]
    r = d.get("/studio/download/%s/html" % one)
    t.eq([r.status, r.headers["content-type"], bool(re.match(r'attachment; filename="[^"]+\.html"', r.headers["content-disposition"]))], [200, "text/html; charset=utf-8", True], "it comes as a file to keep")
    t.eq([bool(re.search(r'<img [^>]*src="data:image/', r.text)), "data:audio/" in r.text], [True, True], "with its pictures and its recordings")
    t.eq(d.get("/studio/api/docs/" + one).json["markdown"], kept, "the document is as it was")


def deck(d, name, exercises):
    os.environ["PATH"] = ""
    made = d.post("/exercises/api/decks", {"name": name, "lang": "it"}).json["deck"]
    api = "/exercises/api/decks/" + made["path"]
    import decks
    for f in (ASSETS / "images").iterdir():
        decks.add_image(made["folder"], made["slug"], f.name, f.read_bytes())
    for f in (ASSETS / "audio").iterdir():
        decks.add_audio(made["folder"], made["slug"], f.name, f.read_bytes())
    return made, api, [d.post(api + "/items", {"markdown": m}).json["item"]["id"] for m in exercises]


@test("exercises picked from a deck, as a page that crams them")
def _(t):
    d = t.door()
    blocks = re.findall(r"^:::exercise[^\n]*\n.*?^:::\s*$", (STARTERS / "it.md").read_text(encoding="utf-8"), re.S | re.M)
    made, api, ids = deck(d, "Italiano: esercizi", blocks)
    before = d.get(api).json["items"]
    r = d.post(api + "/export-html", {"ids": ids[::2]})
    page, cards = r.text, data(r.text, "parseh-cards")
    t.eq([r.status, r.headers["content-type"], 'filename="%s.html"' % made["slug"] in r.headers["content-disposition"]], [200, "text/html; charset=utf-8", True], "it comes as a file named after the deck")
    t.eq([c["item"]["excerpt"] for c in cards], [i["excerpt"] for i in before[::2]], "the picked ones are in it, and only those")
    t.eq({tuple(sorted(c)) + tuple(sorted(c["item"])) for c in cards}, {("html", "item", "solution", "excerpt", "id", "label", "subtype")}, "with nothing of their schedule, tags or source")
    t.eq([c["item"]["id"] for c in cards if c["item"]["id"] in ids] + [i["id"] for i in before if i["markdown"] in page], [], "nor how the deck names or writes them")
    t.eq([rules(page)["connect-src"], look(page), foot(page)], [["'none'"], SEPIA, FOOT], "it asks nobody, opens on sepia, and says where it comes from")
    t.eq(d.get(api).json["items"], before, "the deck is as it was, nothing scheduled")
    t.ok(d.post(api + "/export-html", {"ids": []}).status >= 400, "with none picked there is no page")


@test("a page whose drawings could not be made")
def _(t):
    import htmlgen
    d = t.door()
    card = ":::exercise flashcard\ncard-type: jolly\nfront-primary: |\n  ::::latex\n  \\ce{H2O}\n  ::::\nfront-secondary: Che cos'e?\nback-primary: acqua\n:::\n"
    was = dict(htmlgen.LATEX)

    def said(answer):
        htmlgen.LATEX.update(draw=lambda tex, theme, **k: answer, draw_all=None)
        r = d.post(api + "/export-html", {"ids": ids})
        c = data(r.text, "parseh-cards")[0]
        return [r.headers["x-parseh-drawings-failed"], 'class="latex-fail"' in c["html"], 'class="latex-fail"' in c["solution"]]
    htmlgen.LATEX.update(draw=lambda *a, **k: {"ok": False, "kind": "compile", "said": "x"}, draw_all=None)
    _made, api, ids = deck(d, "Italiano: disegni", [card])
    t.eq(said({"ok": True, "key": "k" * 16, "url": "/latex/k.svg", "w": 40}), ["0", False, False], "drawings that were made are not counted as failed")
    t.eq(said({"ok": False, "kind": "compile", "said": "LaTeX stopped."}), ["1", True, True], "one that was not is counted once, and its place says why")
    htmlgen.LATEX.update(was)
