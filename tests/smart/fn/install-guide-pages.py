# SPDX-License-Identifier: GPL-3.0-or-later
"""WHAT A PAGE OF THE GUIDE BECOMES (html-guide/engine/): small pages written here, compiled, and the HTML read.  Hugo's Markdown, Parseh's
dialect drawn by the studio's own renderer, the shortcodes, the drawings made beforehand.  The site around them: fn/install-guide-site.py."""
import html as H
import json
import re
import sys
import textwrap

from fn import ROOT, test

GUIDE = ROOT / "html-guide"
sys.path.insert(0, str(GUIDE))
from engine import blocks, cssscope, drawings, fingerprint, frontmatter, highlight, inline, qr, render, shortcodes, site, studio      # noqa: E402,F401 -- (read once: a fault is put into what is there)
PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c63f8cfc0f01f0005000201a5f3c1a50000000049454e44ae426082")


def made(t, files, drawn=()):
    """The pages compiled -> (the folder, the article of a page, the whole page, what was said)."""
    from engine.site import Site
    for rel, text in files.items():
        p = t.tmp / "markdown" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text if isinstance(text, bytes) else textwrap.dedent(text).lstrip("\n").encode())
    for key, inline in drawn:
        folder = t.tmp / "markdown/drawings"
        folder.mkdir(exist_ok=True)
        (folder / (key + ".svg")).write_text('<svg xmlns="http://www.w3.org/2000/svg" width="23.67" height="12.5"><path d="M0 0h20v10z"/></svg>')
        (folder / (key + ".json")).write_text(json.dumps({"w": 23.67, "h": 12.5, "d": 3.5} if inline else {"w": 80.0, "h": 40.0}))
    report, site = Site(GUIDE, src=t.tmp / "markdown").build(t.tmp / "site"), t.tmp / "site"
    page = lambda rel: (site / rel).read_text(encoding="utf-8")

    def body(rel):
        m = re.search(r'<div class="sheet"[^>]*>(.*)</div>\s*</article>', page(rel), re.S)
        return m[1] if m else ""
    return site, body, page, [str(p) for p in report.problems]


plain = lambda x: H.unescape(re.sub(r"<[^>]+>", "", x))


def shows(t, text, rows):
    for what, part in rows:
        t.has(text, re.compile(part[1:], re.S) if part.startswith("~") else part, what)


@test("code is shown as it is written")
def _(t):
    _s, body, _p, said = made(t, {"code.md": """
        ---
        title: Code
        ---
        ```markdown
        [x]{tl} and **b** and <b>tag</b> & "quotes" -- dashes...
        {{< figure src="missing.png" >}}
        :::exercise single-choice
        - [x] a
        :::
        ```

        A span: `[x]{tl} **b** {{< ref "nowhere.md" >}}` and ``a ` tick``.

        ````text
        ```python
        print("nested")
        ```
        ````

        ```python {linenos=true,hl_lines=[2],linenostart=5}
        a = 1
        b = "two"  # marked
        ```

        ~~~
        tildes, no language
        ~~~
        """})
    b = body("code.html")
    block = (re.search(r'<div class="g-code" data-code="markdown">.*?</pre></div>', b, re.S) or [""])[0]
    t.has(plain(block), '[x]{tl} and **b** and <b>tag</b> & "quotes" -- dashes...{{< figure src="missing.png" >}}:::exercise single-choice- [x] a:::', "each line of it")
    t.eq([x for x in ("<strong>", 'class="exercise"', "<figure") if x in b], [], "nothing in it is read as a page")
    t.eq(said, [], "nor run")
    t.eq((b.count('class="g-copy"'), re.findall(r'<span class="g-code-lang">([^<]*)</span>', b)[:1], '<span class="g-code-lang">Python</span>' in b), (4, ["Markdown"], True), "each block has its Copy, and says its language")
    shows(t, b, [("a piece of code in a line", '<code>[x]{tl} **b** {{&lt; ref "nowhere.md" &gt;}}</code>'), ("with a tick in it", "<code>a ` tick</code>"), ("a longer fence holds a shorter one", "```python"),
                 ("numbered from where it says", '<span class="g-ln" aria-hidden="true">5</span>'), ("the line it marks", r'~<span class="g-line g-hl"><span class="g-ln"[^>]*>6</span>')])


@test("a tab in code stays a tab")
def _(t):
    from engine import blocks
    _s, body, _p, _said = made(t, {"tabs.md": "---\ntitle: Tabs\n---\n```make\nall:\n\techo \"hi\"\n```\n\n```text\na\tb\tc\n```\n\n{{< highlight bash >}}\n\techo highlighted\n{{< /highlight >}}\n\n- an item\n\n  ```make\n"
                                              "  in-a-list:\n  \techo listed\n  ```\n\n> ```make\n> in-a-box:\n> \techo boxed\n> ```\n\n- a list item\n\t- nested by a tab\n"})
    b = body("tabs.html")
    lines = [plain(x) for x in re.findall(r'<span class="g-line[^"]*">(.*?)</span>(?=<span class="g-line|</code>)', b)]
    for what, line in (("a recipe's line", '\techo "hi"'), ("a table's", "a\tb\tc"), ("in a shortcode", "\techo highlighted"), ("in a list", "\techo listed"), ("in a box", "\techo boxed")):
        t.eq(line in lines, True, what)
    t.has(b, re.compile(r"<li>a list item\s*<ul><li>nested by a tab</li></ul></li>"), "a list may be nested by one")
    for what, args, want in (("spaces before it", ("  \tx", 0, 2), "\tx"), ("half of one", ("\t\tx", 0, 2), "  \tx"), ("after a mark", (">\tfoo", 0, 2), "  foo"), ("from the second column", ("\tx", 2, 2), "x"), ("past the end", ("ab", 0, 5), "")):
        t.eq(blocks._cut(*args), want, "columns cut off a line: " + what)


@test("Hugo's Markdown")
def _(t):
    site, body, _p, _said = made(t, {"hugo.md": """
        +++
        title = "Hugo"
        weight = 1
        +++
        Title one
        =========

        Title two
        ---------

        #### Four ####

        ### Custom {#my-id .fancy}

        ### Custom

        - one
          - two
            - three
        - [ ] todo
        - [x] done

        7. seven
        8. eight

        | L | C | R |
        |:--|:-:|--:|
        | a \\| b | [a link](other.md) | -- |

        ~~gone~~, _em_, __strong__, ***both***, snake_case_word.

        "Quoted" -- and --- and... it's a -> b.

        Term
        : Definition

        A [ref link][r] and [r] and <https://example.org> and https://bare.example.com.

        [r]: https://example.com/ref "The title"

        Note[^n] and ^[inline].

        [^n]: The note.

        A line  \n        broken, and\\
        again. \\*not em\\* &copy;
        """, "other.md": '{"title": "Other", "weight": 2}\nOther page.\n', "twice.md": "## A\n\n## A\n\n## A\n",
        "terms.md": "Term one\n: Definition one\n\nTerm two\n: Definition two a\n: Definition two b\n\nParagraph.\n\nName\nAlias\n: One definition for two terms\n"})
    shows(t, body("hugo.html"), [
        ("a title underlined", '<h1 class="g-h1" id="title-one">Title one'), ("a section, numbered", r'~<h2 class="section" id="title-two"><span class="secnum">1\.</span> Title two'), ("a title closed", '<h4 class="g-h4" id="four">Four<a class="g-anchor"'),
        ("one with its own name and look", '<h3 class="subsection fancy" id="my-id">Custom'), ("one without", '<h3 class="subsection" id="custom">Custom'), ("a list in a list", "<li>one\n<ul><li>two\n<ul><li>three</li></ul></li></ul></li>"),
        ("a thing to do", '<li class="g-task"><input type="checkbox" disabled aria-label="to do"> todo</li>'), ("one that is done", '<input type="checkbox" disabled checked aria-label="done"> done'), ("a list from seven", '<ol start="7"><li>seven</li><li>eight</li></ol>'),
        ("a table's columns", '<th class="a-l">L</th><th class="a-c">C</th><th class="a-r">R</th>'), ("a bar inside a cell", '<td class="a-l">a | b</td>'), ("a link inside one", '<td class="a-c"><a href="other.html">a link</a></td>'), ("the studio's empty cell", '<td class="a-r">—</td>'),
        ("words marked", "<del>gone</del>, <em>em</em>, <strong>strong</strong>, <strong><em>both</em></strong>, snake_case_word."), ("quotes and dashes", "“Quoted” – and — and… it’s a"), ("the studio's arrow", '<span class="arrow">→</span>'),
        ("a term and what it is", '<dl class="desc g-dl"><div class="di"><dt>Term</dt><dd>Definition</dd></div></dl>'), ("a link named elsewhere", '<a class="lnk" href="https://example.com/ref" title="The title" target="_blank" rel="noopener noreferrer">ref link</a>'),
        ("by its name alone", ">r</a>"), ("an address in brackets", 'href="https://example.org"'), ("a bare one", 'href="https://bare.example.com"'), ("a note", '<span class="fncloud" role="tooltip" id="fn-2">The note.</span>'),
        ("a note where it stands", '<span class="fncloud" role="tooltip" id="fn-1">inline</span>'), ("the notes at the end", "<h4>Notes</h4>"), ("a line broken, a sign escaped", "A line<br>broken, and<br>again. *not em* ©")])
    t.eq(re.findall(r'<h2 class="section" id="([^"]+)"', body("twice.html")), ["a", "a-1", "a-2"], "the same title three times")
    shows(t, body("terms.html"), [("two meanings of a term, each on its line", '<dl class="lex g-dl"><div class="di"><dt>Term one</dt><dd>Definition one</dd></div><div class="di"><dt>Term two</dt><dd>Definition two a</dd><dd>Definition two b</dd></div></dl>'),
                                  ("two terms of one meaning", '<dl class="lex g-dl"><div class="di"><dt>Name</dt><dt>Alias</dt><dd>One definition for two terms</dd></div></dl>')])
    nav = json.loads((site / "nav.js").read_text(encoding="utf-8").split("=", 1)[1].rstrip().rstrip(";"))["tree"]
    t.eq([n["t"] for n in nav][:2], ["Hugo", "Other"], "their places, whichever way the page says its own")


@test("Parseh's dialect")
def _(t):
    _s, body, page, _said = made(t, {"fa.md": """
        ---
        title: Persian
        ---
        The word [کتاب]{tl} and a run کتاب here, [تند]{teal}, [آهسته]{translit:âheste}.

        ## [کتاب]{teal} | ketâb | Arabic | = *book*

        ## 3. Numbered by hand = *gloss*

        > A box with **bold**.

        :::exercise single-choice
        prompt: Choose.
        - [x] right
        - [ ] wrong
        :::

        A formula [x^2 + [0,1)]{math} and [a]{teal} then [b^2]{math}.

        A commutator [[A,B]]{math}, a [link](https://example.org/m) then [c^2]{math}, and [d]{teal} [e^2]{math}.

        :::math
        \\int_0^1 x\\,dx
        :::
        """, "one.md": "A commutator [[A,B]]{math} alone.\n", "ja.md": "---\ntitle: Japanese\ntarget: ja\n---\n[猫]{kana:ねこ translit:neko} = *cat*\n"})
    formula = lambda x: '<span class="math" data-tex="%s">' % x
    teal = lambda x: '<span class="fac fac-teal" data-color="teal">%s</span>' % x
    shows(t, body("fa.html"), [
        ("a marked word knows its language", '~<span class="fa fa-l fa-rich" dir="rtl" lang="fa"[^>]*>کتاب</span>'), ("so does one met in the text", r'~<span class="fa" dir="rtl" lang="fa" data-fa="کتاب" data-occ="\d">کتاب</span>'), ("a colour", 'class="fac fac-teal"'),
        ("a transliteration", 'data-translit="âheste"'), ("a word's own section", '<section class="voce"'), ("its word", '~<div class="voce-fa fac fac-teal" dir="rtl" lang="fa"[^>]*>کتاب</div>'), ("its sound", '<div class="voce-translit">ketâb</div>'),
        ("a number written by hand", r'~id="numbered-by-hand"><span class="secnum">1\.</span> Numbered by hand<a'), ("a box", '<div class="box"><p>A box with <strong>bold</strong>.</p></div>'), ("an exercise", '<section class="exercise" data-exercise="1" data-subtype="single-choice"'),
        ("the button that checks them", 'class="btn primary ex-correct-all"'), ("a formula with a bracket", formula("x^2 + [0,1)")), ("a colour before a formula", teal("a")), ("a formula after a colour", formula("b^2")), ("one that is a bracket", formula("[A,B]")),
        ("a link before one", ">link</a>"), ("a formula after a link", formula("c^2")), ("a colour beside one", teal("d")), ("a formula beside a colour", formula("e^2")), ("one on its own", '<div class="math mathblock" data-tex="\\int_0^1 x\\,dx"')])
    t.eq([[x in page(p + ".html") for x in ("_parseh/app.js", "_parseh/mathjax.js")] for p in ("fa", "one", "ja")], [[True, True], [False, True], [True, False]], "each page loads what it needs: the studio's script, what draws a formula")
    shows(t, page("ja.html"), [("a page's own language", '<div class="sheet" lang="en" data-lang="ja" style="--fa-scale:1.20">'), ("a reading", 'data-kana="ねこ"')])


OWN = {"fa": "کتاب", "ar": "كتاب", "ja": "猫", "zh": "猫", "hi": "किताब"}         # a word in the letters of each language that has its own


@test("the studio's cloud on the guide's words")
def _(t):
    import languages
    site, body, page, _said = made(t, {"mixed.md": """
        ---
        title: Mixed
        ---
        A Persian word [تند]{translit:tond}, and a colour alone [کتاب]{teal}.

        ```parseh-example
        ---
        target: ja
        ---
        [漢字]{kana:かんじ} and [東京]{translit:Tōkyō}
        ```

        ```parseh-example
        ---
        target: it
        ---
        [la casa]{translit:la càṡa}
        ```
        """, "colour.md": "A word [کتاب]{teal} and a run کتاب, [تند]{tl}.\n", "none.md": "Words only.\n", "note.md": "It shrinks^[to [می‌رم]{translit:mi-ram}.].\n", "ex.md": "[تند]{translit:tond}\n\n:::exercise single-choice\nprompt: Choose.\n- [x] right\n- [ ] wrong\n:::\n",
        **{"l-%s.md" % c: "---\ntarget: %s\n---\n[%s]{translit:sound}\n" % (c, OWN.get(c, "casa")) for c in languages.CODES}})
    kept = lambda p: re.findall(r'<script id="langs-json" type="application/json">(.*?)</script>', page(p + ".html"), re.S)
    records = lambda p: {r["code"]: r for r in json.loads(kept(p)[0].replace("<\\/", "</"))}
    t.eq({p: (page(p + ".html").count("_parseh/app.js"), len(kept(p))) for p in ("mixed", "ex", "colour", "none", "note")}, {"mixed": (1, 1), "ex": (1, 1), "colour": (0, 0), "none": (0, 0), "note": (0, 0)}, "its script and its languages are where a word has a sound to show, and nowhere else")
    t.eq([page(p).index('id="langs-json"') < page(p).index("_parseh/app.js") for p in ("mixed.html", "ex.html")], [True] * 2, "the languages before what reads them")
    t.has(page("note.html"), 'data-translit="mi-ram"', "a sound inside a note is kept")
    got = records("mixed")
    t.eq({c: (r.get("translit_label"), bool(r.get("reading")), r.get("reading_label") or None) for c, r in got.items()}, {"fa": ("transliteration", False, None), "it": ("pronunciation", False, None), "ja": ("rōmaji", True, "kana")}, "the languages of its words, with their names for a sound")
    t.eq({c: sorted(records("l-" + c)) for c in languages.CODES}, {c: [c] for c in languages.CODES}, "a page of one language has that one, in every language")
    shows(t, body("mixed.html"), [("a word in " + c, part) for c, part in (("Persian", '<span class="fac" data-translit="tond"><span class="fa" dir="rtl" lang="fa"'), ("Japanese", '<span class="fac" data-kana="かんじ"><span class="fa" dir="ltr" lang="ja"'), ("Italian", '<span class="fac" data-translit="la càṡa"><span class="fa" dir="ltr" lang="it"'))])
    t.eq("</" in kept("mixed")[0], False, "nothing in them can end the script")
    t.has((site / "_parseh/app.js").read_text(encoding="utf-8"), "function bindPageCloud(", "the script has the cloud")


@test("where Parseh's reading wins over Hugo's")
def _(t):
    _s, body, _p, _said = made(t, {"wins.md": """
        ---
        title: Wins
        ---
        > quoted?

        ## word | translit | etym

        The mark [text]{teal} and [*not em* `x`]{tl} and `[x]{tl}` and *em* and **b**.

        ![cap](pic.png){width=50 align=center}

        ![plain](pic.png)

        <b>html</b> <!-- gone --> kept

            indented is text

        | a | b |
        |---|---|
        | [link](wins.md) | `c` |
        """, "pic.png": PNG})
    b = body("wins.html")
    shows(t, b, [("a quotation is a box", '<div class="box"><p>quoted?</p></div>'), ("bars in a title of other letters are a title", '<h2 class="section" id="word--translit--etym">'), ("a colour", '<span class="fac fac-teal" data-color="teal">text</span>'),
                 ("a word's mark takes what is in it as it is", r'~<span class="fa fa-l fa-rich"[^>]*>\*not em\* `x`</span>'), ("a mark in code is code", "<code>[x]{tl}</code>"), ("the rest is Markdown", "<em>em</em> and <strong>b</strong>"),
                 ("a picture with its size", r'~<figure class="img align-center" data-width="50"[^>]*style="width:50%;margin-left:25\.00%"><img loading="lazy" decoding="async" src="pic.png"'), ("one without", '<p><img loading="lazy" decoding="async" class="g-img" src="pic.png" alt="plain"></p>'),
                 ("HTML is shown, a comment is not", "&lt;b&gt;html&lt;/b&gt;  kept"), ("indented text is text", "<p>indented is text</p>"), ("a link in a cell", '<td class="a-l"><a href="wins.html">link</a></td><td class="a-l"><code>c</code></td>')])
    t.eq([x for x in ("<blockquote", "gone", "<pre") if x in b], [], "and nothing is left of Hugo's")


@test("a list is the studio's")
def _(t):
    from engine.studio import htmlgen
    cases = {"margin": "- one\n- two\na line at the margin\n", "indented": "1. a\n  carried on by two spaces\n", "nested": "- a\n  - b\n  carried on under b\n", "box": "> - in a box\n> at the margin of the box\n"}
    _s, body, _p, _said = made(t, {**{k + ".md": "---\ntitle: %s\n---\n%s" % (k, v) for k, v in cases.items()}, "blank.md": "---\ntitle: blank\n---\n1. a\n\n1. b\n"})
    shape = lambda x: re.sub(r"\s*\n\s*", "", re.sub(r'<footer class="colophon">.*?</footer>', "", re.sub(r' data-src-line="\d+"', "", x), flags=re.S)).strip()
    for k, v in cases.items():
        t.eq(shape(body(k + ".html").split("</header>", 1)[1]), shape(htmlgen.render_document(v)["html"]), "a line under an item: " + k)
    shows(t, body("margin.html") + body("blank.html"), [("at the margin it ends the list", "<ul><li>one</li><li>two</li></ul>\n<p>a line at the margin</p>"), ("an empty line between two items does not", "<ol><li><p>a</p></li><li><p>b</p></li></ol>")])


@test("shortcodes")
def _(t):
    site, body, _p, said = made(t, {"sec/_index.md": "---\ntitle: Section\n---\nThe section.\n", "sec/page.md": """
        ---
        title: Page
        answer: 42
        ---
        {{< figure src="../shots/a.png" alt="A" caption="The *caption*" title="T" link="../top.md" >}}

        {{< details summary="Open me" open=true >}}
        Inside **bold**.

        - a list
        {{< /details >}}

        See [top]({{< ref "top.md" >}}), [the heading]({{< relref "/top.md#h" >}}) and {{< param "answer" >}}.

        {{< youtube id="aqz-KE-bpKQ" start="30" title="Big Buck Bunny" >}}

        {{< vimeo 55073825 >}}

        {{< qr text="https://example.org" >}}

        {{< highlight python "linenos=true" >}}
        x = 1
        {{< /highlight >}}

        {{< nosuch a="b" >}}

        Shown, not run: {{</* figure src="x.png" */>}}.

        {{% comment %}} for the editors only {{% /comment %}}

        {{< figure src="../shots/a.png"
            alt="Over two lines" >}}
        """, "top.md": "---\ntitle: Top\n---\n## H\n", "shots/a.png": PNG, "broken.md": "---\ntitle: Broken\n---\n{{< ref \"nowhere.md\" >}}\n"})
    b = body("sec/page.html")
    shows(t, b, [("a figure", '<figure class="g-figure"><a href="../top.html"><img loading="lazy" decoding="async" src="../shots/a.png" alt="A"></a><figcaption><h4>T</h4><p>The <em>caption</em></p></figcaption></figure>'), ("one over two lines", 'alt="Over two lines"'),
                 ("details", '<details class="g-details" open><summary>Open me</summary><p>Inside <strong>bold</strong>.</p>\n<ul><li>a list</li></ul></details>'), ("a page named", '<a href="../top.html">top</a>'), ("a place in it", '<a href="../top.html#h">the heading</a>'),
                 ("a value of the page's own", " and 42."), ("a video, from where it starts", "https://www.youtube-nocookie.com/embed/aqz-KE-bpKQ?rel=0&amp;start=30"), ("its title for who cannot see it", 'title="Big Buck Bunny"'), ("the other site's", "https://player.vimeo.com/video/55073825?dnt=1"),
                 ("a code to scan", '~<figure class="g-qr"[^>]*><svg xmlns="http://www.w3.org/2000/svg"'), ("code with its lines numbered", '<div class="g-code g-numbered" data-code="python">'), ("one nobody knows is shown as a mistake", '<div class="g-error" role="note">Unknown shortcode <code>{{&lt; nosuch'),
                 ("one escaped is shown", 'Shown, not run: {{&lt; figure src="x.png" &gt;}}.')])
    t.eq([x for x in ("<figcaption>Big Buck Bunny", "for the editors only") if x in b], [], "a video's title is not a caption, and a comment is not shown")
    t.eq((site / "shots/a.png").read_bytes(), PNG, "its picture goes with the page")
    t.eq([any(re.match(x, p) for p in said) for x in (r"warning: markdown/sec/page.md:\d+: .*unknown shortcode \{\{< nosuch >\}\}", r"error: markdown/broken.md:4: ref: no page 'nowhere.md'")], [True] * 2, "who compiles is told of the one nobody knows, and of a page that is not there")


LATEX = """
    ---
    title: Drawn
    ---
    A mark [\\ce{H2O}]{latex chemistry} in a line.

    ::::latex chemistry {width=45}
    \\ce{2H2 + O2 -> 2H2O}

    \\ce{H2O}
    ::::

    ```parseh-example
    ::::latex drawing
    \\draw (0,0) -- (1,1);
    ::::
    ```
"""


def keys():
    from engine import drawings as D
    return [(D.key_of(tex, D.starter(theme), inline), inline) for tex, theme, inline in (("\\ce{H2O}", "chemistry", True), ("\\ce{2H2 + O2 -> 2H2O}\n\n\\ce{H2O}", "chemistry", False), ("\\draw (0,0) -- (1,1);", "drawing", False))]


@test("a drawing in LaTeX: its block")
def _(t):
    from engine import blocks, drawings as D
    kinds = lambda lines, at=1: (lambda n, _f, _d, p: ([x["kind"] for x in n], n, p))(*blocks.parse(lines, at))
    k, n, p = kinds(["Before", "::::latex chemistry {width=45}", "\\ce{H2O}", "", "still the block", "::::", "After"])
    t.eq((k, len(n[1]["source"]), n[1]["line"], n[1]["closed"], p), (["para", "latex", "para"], 5, 2, True, []), "from its four colons to its four, an empty line in it")
    k, n, _p = kinds(["::::latex", "a", ":::", "b", "::::"])
    t.eq((k, len(n[0]["source"])), (["latex"], 5), "three colons do not end it")
    k, n, p = kinds(["::::latex", "a", "b"], 5)
    t.eq((k, n[0]["closed"], [(x[0], "::::" in x[1]) for x in p]), (["latex"], False, [(5, True)]), "one that never ends says so, with its line")
    t.eq(kinds(["```markdown", "::::latex", "a", "::::", "```"])[::2], (["code"], []), "in code it is code")
    chem = D.starter("chemistry")
    key = D.key_of("a", chem, False)
    t.eq((bool(re.match(r"^[0-9a-f]{24}$", key)), D.key_of("a", D.starter("Chemistry"), False)), (True, key), "a drawing's own name, its theme in any letters")
    t.eq([D.key_of(*x) == key for x in (("b", chem, False), ("a", chem, True), ("a", D.starter("drawing"), False), ("a", dict(chem, packages=chem["packages"] + ["tikz"]), False))], [False] * 4, "another drawing, place, theme or package has another")
    t.eq((D.starter(None)["name"], D.starter("")["name"], D.starter("nosuchtheme"), [x for x in D.THE_STARTERS if not D.starter(x)]), ("default", "default", None, []), "the themes there are")


@test("a drawing in LaTeX, made beforehand")
def _(t):
    from engine.studio import htmlgen
    marker = lambda tex, theme=None, **_k: {"ok": False}
    htmlgen.set_latex(marker, None, "/settings")
    htmlgen.URL_BASE = "/studio"                                 # as Parseh sets it for its own pages
    drawn = keys()
    site, _b, page, said = made(t, {"sec/drawn.md": LATEX.replace("Drawn", "Nested"), "drawn.md": LATEX}, drawn)
    t.eq(said, [], "nothing is missing")
    (mark, _i), (block, _j), _last = drawn
    for rel, up in (("drawn.html", ""), ("sec/drawn.html", "../")):
        x = page(rel)
        t.has(x, re.compile(r'<figure class="latex align-center" data-latex-key="%s"[^>]*style="width:45%%;margin-left:27\.50%%"><img [^>]*src="%sdrawings/%s\.svg"' % (block, re.escape(up), block)), "the block's picture, of its width: " + rel)
        t.has(x, re.compile(r'<img [^>]*class="latex-inline" src="%sdrawings/%s\.svg"[^>]*style="width:2\.367em;height:1\.250em;vertical-align:-0\.350em"' % (re.escape(up), mark)), "the one in a line, standing on it: " + rel)
        t.eq((x.count('<figure class="latex'), [y for y in ("latex-fail", "shown here as it is written", 'src="/studio') if y in x]), (2, []), "and nothing of its source: " + rel)
    t.eq([(site / "drawings" / (k + e)).is_file() for k, _x in drawn for e in (".svg", ".json")], [True] * 6, "the pictures go with the pages")
    box = re.search(r'<div class="g-example">(.*?)</figure></div></div>', page("drawn.html"), re.S)[1]
    left, right = box.split('class="g-example-out"', 1)
    t.eq(('data-code="parseh"' in left, "::::latex drawing" in plain(left), ">Result<" in right, '<figure class="latex' in right), (True,) * 4, "an example shows what is written and what it becomes, in one box")
    t.eq((htmlgen.LATEX["draw"] is marker, htmlgen.LATEX["settings"], htmlgen.URL_BASE), (True, "/settings", "/studio"), "the studio draws as it did before")
    from engine import drawings as D
    try:
        with D.Drawings(t.tmp).installed(lambda: None):
            inside = htmlgen.LATEX["draw"] is marker
            raise RuntimeError
    except RuntimeError:
        t.eq((inside, htmlgen.LATEX["draw"] is marker), (False, True), "even after a page that broke")


@test("a drawing in LaTeX that nobody made")
def _(t):
    _s, _b, page, said = made(t, {"drawn.md": LATEX, "t.md": "---\ntitle: T\n---\nA [x]{latex nosuch} mark.\n"})
    t.eq([[x in p for x in ("warning", "no pre-drawn picture", "build.py --draw")] for p in said if "drawn.md" in p], [[True] * 3] * 3, "each is told, with how to make it")
    t.eq([("starter themes" in p, "nosuch" in p) for p in said if "/t.md" in p], [(True, True)], "a theme that is not the guide's is told too")
    x = page("drawn.html")
    t.eq((x.count('class="latex-fail"'), "shown here as it is written" in x, 'data-latex-src="\\draw (0,0) -- (1,1);"' in x), (2, True, True), "it is shown as it is written, in a frame")
    t.has(x + page("t.html"), re.compile(r'<code class="latex-inline-src[^>]*>\\ce\{H2O\}</code>.*latex-inline-src', re.S), "in a line, as code")
    t.eq([y for y in ("<p>::::latex", '<figure class="latex') if y in x], [], "never as text")


@test("the parts a page is made with")
def _(t):
    from engine import blocks, cssscope, frontmatter as F, highlight, qr
    from engine.inline import typographer
    fm, body, line, kind = F.split("---\ntitle: \"A: b\"\nweight: 3\ndraft: false\ntags: [a, 'b c']\nparams:\n  x: 1\n  y:\n    - one\n    - two\ntext: |\n  line one\n  line two\n---\nBody\n")
    t.eq((kind, line, body, fm), ("yaml", 15, "Body\n", {"title": "A: b", "weight": 3, "draft": False, "tags": ["a", "b c"], "params": {"x": 1, "y": ["one", "two"]}, "text": "line one\nline two\n"}), "what a page says of itself, in YAML")
    t.eq(F.split('+++\ntitle = "T"\nweight = 2\n[params]\nk = [1, 2]\n+++\n')[::3], ({"title": "T", "weight": 2, "params": {"k": [1, 2]}}, "toml"), "in TOML")
    t.eq((lambda f, b, _l, k: (k, f, b))(*F.split('{"Title": "J", "weight": 4}\nbody')), ("json", {"title": "J", "weight": 4}, "body"), "in JSON")

    def refused(what, *a):
        try:
            what(*a)
        except (F.FrontMatterError, ValueError):
            return True
    t.eq(refused(F.split, "---\ntitle: never closed\n"), True, "never closed, it is refused")
    t.eq(typographer('"a" -- b --- c... -> d --> e'), "“a” – b — c… -> d --> e", "arrows are left alone")
    a, b = highlight.render_lines("## کتاب | ketâb\n[x]{tl} and **b**", "markdown")
    t.eq([x in y for x, y in (('<span class="t-head">## کتاب | ketâb</span>', a), ('<span class="t-mark">[x]{tl}</span>', b), ('<span class="t-strong">**b**</span>', b))], [True] * 3, "the dialect in colours")
    t.eq((highlight.render_lines('x = """a\nb"""', "python")[1], highlight.render_lines("<a & b>", "nosuchlanguage")), ('<span class="t-str">b"""</span>', ["&lt;a &amp; b&gt;"]), "a string over two lines, and a language nobody knows")
    nodes, _f, _d, problems = blocks.parse(["", "para", "", "```", "open"], 10)
    t.eq(([(n["kind"], n["line"]) for n in nodes], problems[0][0]), ([("para", 11), ("code", 13)], 13), "each block knows its line")
    css = cssscope.scope(':root{--a:1}\nbody{margin:0}\nhtml{height:100%}\nbody[data-theme="dark"]{--a:2}\n.sheet p,a:hover{color:red}\n@media (max-width:600px){.x{top:0}}\n@font-face{font-family:F;src:url(fonts/f.woff2)}\n.modal-overlay{z-index:9}\nbody.barhidden .topbar{top:0}')
    I = ":is(.pz,.modal-overlay)"
    shows(t, css, [("the studio's look stays in the article: its values", I + "{--a:1}"), ("the page's own", I + "{margin:0}"), ("the dark one", 'html[data-sheet="dark"] ' + I + "{--a:2}"), ("each of two", I + " .sheet p," + I + " a:hover{color:red}"), ("on a narrow screen", "@media (max-width:600px){\n" + I + " .x{top:0}"),
                   ("a font", "@font-face{font-family:F;src:url(fonts/f.woff2)}"), ("a dialog over it", ".modal-overlay{z-index:9}"), ("what the page is marked with", "body.barhidden " + I + " .topbar{top:0}")])
    t.lacks(css, "height:100%", "and nothing for the whole page")
    m = qr.matrix("hello", "medium")
    t.eq((len(m), len(qr.matrix("x" * 300, "low")), refused(qr.matrix, "x" * 3000, "high")), (21, 61, True), "a code to scan is as large as its text needs, and no larger than there is")
    t.eq([m[y][x:x + 7] + m[y + 1][x:x + 7] for x, y in ((0, 0), (14, 0), (0, 14))] + [m[13][8]], [[True] * 8 + [False] * 5 + [True]] * 3 + [True], "with the three squares a camera looks for")
