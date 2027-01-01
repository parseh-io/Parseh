# SPDX-License-Identifier: GPL-3.0-or-later
"""engine.written -- the written entries' figures, and the shortcode that puts them on a page.

    {{< written "fa" "entries" >}}      a number inside a sentence (`written` alone: every language together)
    {{< written-word "ca" "ingrés" "gaps" >}}   a fact of one word: rank, gaps, uses, share, meanings, example, translation
    {{< written-table "stand" >}}       a table with a row for every language (TABLES, below)
    {{< written-chart >}}               the curves, one small one a language

NO NUMBER OF THIS KIND IS TYPED ON A PAGE.  They are worked out by tools/written/guide.py from the state files and the
entries.  An install has no tools/: html-guide/written.json is its copy, written by every compile into site/ made in a
checkout, committed beside site/ and held to the sources by tests/smart/fn/install-guide-written.py.  A language whose
file of entries comes or goes is in or out of every table with no change here or in the page.
Standard library only."""
import datetime
import importlib.util
import json
import sys
from pathlib import Path

from .studio import htmlgen

esc = htmlgen.esc
GUIDE = Path(__file__).resolve().parent.parent
KEPT = GUIDE / "written.json"
TOOL = GUIDE.parent / "tools" / "written" / "guide.py"
_read = {}


def measure():
    """What the tool says of the files there are now, as text; None in an install, which has no tool.  Read in this
    process, and its modules let go after: their names are short ones ("common"), and somebody else's may be here."""
    if not TOOL.is_file():
        return None
    folder = str(TOOL.parent)
    before, path = dict(sys.modules), list(sys.path)
    for name in [p.stem for p in TOOL.parent.glob("*.py")]:
        sys.modules.pop(name, None)
    sys.path.insert(0, folder)
    try:
        spec = importlib.util.spec_from_file_location("written_guide", str(TOOL))
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
        return tool.said()
    finally:
        sys.path[:] = path
        for p in TOOL.parent.glob("*.py"):
            sys.modules.pop(p.stem, None)
            if p.stem in before:
                sys.modules[p.stem] = before[p.stem]


def keep():
    """The copy an install reads, brought up to date."""
    said = measure()
    if said and (not KEPT.is_file() or KEPT.read_text(encoding="utf-8") != said):
        KEPT.write_bytes(said.encode("utf-8"))


def figures():
    if not _read:
        said = measure()
        _read.update(json.loads(said if said else KEPT.read_text(encoding="utf-8")))
    return _read


# ------------------------------------------------------------------ numbers
def n(x):
    return "{:,}".format(round(x))


def pc(x):
    return "%.0f%%" % (100 * x) if x >= .0995 or not x else "%.1f%%" % (100 * x)


def about(x):
    """per 1,000 sentences, in the figures a reader can hold"""
    return n(x) if x >= 100 else "%.1f" % x


def each(g, words_=100):
    """what every hundred words asked would add: the measure of whether asking is worth it"""
    return "%.1f" % (words_ * g["explained_per_1000"] / g["heads"]) if g["heads"] else "—"


def every(per_1000):
    """`one more in every N sentences`, rounded as it is said"""
    if not per_1000:
        return "—"
    v = 1000.0 / per_1000
    return n(round(v, -2) if v >= 1000 else round(v, -1) if v >= 100 else v)


NUMBERS = {
    "entries": lambda x: n(x["entries"]), "pairs": lambda x: n(x["pairs"]), "listed": lambda x: n(x["listed"]),
    "asked": lambda x: n(x["asked"]), "rank": lambda x: n(x["rank"]), "unexplained": lambda x: n(x["unexplained"]["heads"]),
    "few": lambda x: n(x["left_out"]["few"]), "explained-uses": lambda x: n(x["left_out"]["share"]),
    "names": lambda x: n(x["left_out"]["names"]), "grammar": lambda x: n(x["left_out"]["grammar"]),
    "expressions": lambda x: n(x["expressions"]), "gaps": lambda x: n(x["gaps_per_1000"]),
    "covered": lambda x: pc(x["covered"]["share"]), "explained": lambda x: pc(x["explained"]["share"]),
    "explained-of-all": lambda x: pc(x["explained"]["share_of_all"]),
    "explained-per-1000": lambda x: about(x["explained"]["per_1000"]), "ruler-rank": lambda x: n(x["ruler"]["rank"]),
    "ruler-asked": lambda x: n(x["ruler"]["asked"]), "explained-to-ruler": lambda x: about(x["explained_above_the_ruler"]),
    "rank-before": lambda x: n(x["rank_before"]),
    "below-to-rank": lambda x: n(x["asked_below_the_ruler"]["to_the_rank"]), "further": lambda x: n(x["asked_below_the_ruler"]["further"]),
    "explained-below-ruler": lambda x: about(x["asked_below_the_ruler"]["explained_per_1000"]),
    "missing": lambda x: n(x["missing"]["heads"]), "missing-adds": lambda x: about(x["missing"]["explained_per_1000"]),
    "after": lambda x: n(x["after"]["heads"]), "after-adds": lambda x: about(x["after"]["explained_per_1000"]),
    "after-every": lambda x: every(x["after"]["explained_per_1000"]),
    "first-rank": lambda x: n((x["written_from"] or x)["rank"]), "first-listed": lambda x: n((x["written_from"] or x)["listed"]),
    "first-pairs": lambda x: n((x["written_from"] or x)["pairs"]), "tokens": lambda x: n(x["tokens_per_entry"]),
    "counted": lambda x: "%d %s" % (int(x["counted"][8:]), datetime.date.fromisoformat(x["counted"]).strftime("%B %Y")),
    "with-entry": lambda x: n(x["on_the_list_with_an_entry"]), "kept-out": lambda x: words(x["left_out_collections"]),
    "after-each": lambda x: each(x["after"]), "language": lambda x: x["language"]}


def words(names):
    return "" if not names else names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def number(r, pos, line):
    """the text of {{< written … >}}, or None after saying what is wrong"""
    d = figures()
    L = d["languages"]
    of_all = {"entries": lambda: n(sum(x["entries"] for x in L)), "languages": lambda: words([x["language"] for x in L]),
              "how-many": lambda: n(len(L)), "min-gaps": lambda: n(d["rule"]["gaps"]),
              "min-share": lambda: n(100 * d["rule"]["share"]), "band": lambda: n(d["rule"]["band"]),
              "ruler-sentences": lambda: n(1000 / L[0]["ruler"]["per_1000"]),
              # two clauses that are there only while they are true of somebody
              "not-in-use-too": lambda: (lambda m: " (in %s it does not yet)" % words(m) if m else "")(
                  [x["language"] for x in L if not d["in_use"].get(x["code"], {}).get("on")]),
              "in-use": lambda: words([x["language"] for x in L if d["in_use"].get(x["code"], {}).get("on")]),
              "again": lambda: words([x["language"] for x in L if x["written_from"]]),
              "again-more": lambda: (lambda m: " and, for %s, from more sentences" % words(m) if m else "")(
                  [x["language"] for x in L if x["written_from"] and x["pairs"] > x["written_from"]["pairs"]])}
    deck = d.get("in_a_deck", {}).get(pos[0]) if len(pos) == 2 and pos[1].startswith("deck-") else None
    if deck and pos[1][5:] in deck:
        return n(deck[pos[1][5:]])
    if len(pos) == 1 and pos[0] in of_all:
        return of_all[pos[0]]()
    x = next((x for x in L if pos and x["code"] == pos[0]), None)
    if x is None or len(pos) != 2 or pos[1] not in NUMBERS:
        r.ctx.warn("written: nothing called %s" % " ".join(repr(p) for p in pos), line=line)
        return ""
    return NUMBERS[pos[1]](x)


def word(r, pos, line):
    """the text of {{< written-word … >}}: one fact of a word the page follows (EXAMPLES in tools/written/guide.py)"""
    w = figures()["words"].get(" ".join(pos[:2]), {})
    if len(pos) != 3 or pos[2] not in w:
        r.ctx.warn("written-word: nothing known of %s" % " ".join(repr(p) for p in pos), line=line)
        return ""
    return w[pos[2]]


# ------------------------------------------------------------------ tables
def _stand(x):
    w = x["written_from"] or x
    return [x["language"], "**%s**" % n(x["entries"]), "**%s**" % n(w["rank"]), ("first list: " if x["written_from"] else "") + n(w["listed"]), n(w["pairs"])]


def _explain(x):
    return [x["language"], n(x["gaps_per_1000"]), pc(x["covered"]["share"]), "**%s**" % pc(x["explained"]["share"]),
            about(x["explained"]["per_1000"])]


def _again(x):
    k = x["ruler"]
    return [x["language"], n(x["listed"]), "past the list's end" if x["list_ends_above_the_ruler"] else n(k["rank"]),
            "all %s" % n(k["rank"]) if k["asked"] == k["rank"] else "%s of %s" % (n(k["asked"]), n(k["rank"]))]


def _above(x):
    g = x["missing"]
    return g["heads"] and [x["language"], n(g["heads"]), n(g["entries"]), "+" + about(g["explained_per_1000"]), "**+%s**" % each(g)]


def _below(x):
    g = x["after"]
    return g["heads"] and [x["language"], n(g["heads"]), n(g["entries"]), "+" + about(g["explained_per_1000"]), "**+%s**" % each(g)]


def _left_out(x):
    k = x["left_out"]
    added = x["listed"] - (x["unexplained"]["heads"] - sum(k.values()))
    return [x["language"], n(x["unexplained"]["heads"])] + ["−" + n(k[w]) for w in ("few", "share", "names", "grammar")] + [
        "+" + n(added), "**%s**" % n(x["listed"])]


def _collections(x):
    return [x["language"], ", ".join("%s (%s)" % (c["name"], n(c["pairs"])) for c in sorted(x["collections"], key=lambda c: -c["pairs"])),
            n(x["pairs"])]


def _use(x):
    u = figures()["in_use"].get(x["code"])
    return u and [x["language"], n(u["sentences"]), n(u["changed"]), "**%d**" % u["better"], n(u["worse"]), n(u["same"]),
                  "%d → %d" % (u["wrong_before"], u["wrong_after"])]


TABLES = {
    "use": (_use, "Language", "Sentences", "Phrases that changed", "Better with the entries", "Worse", "The same", "Misleading notes, before → after"),
    "stand": (_stand, "Language", "Written entries", "Rank reached", "Words on the list", "Sentence pairs read"),
    "explain": (_explain, "Language", "Gaps met in 1,000 sentences", "Covered", "Explained", "Gaps explained in 1,000 sentences"),
    "again": (_again, "Language", "Words on the new list", "The line is at rank", "Words above it asked about"),
    "above": (_above, "Language", "Words not asked about yet", "Entries expected", "Gaps they would explain in 1,000 sentences", "The same, for each 100 words"),
    "below": (_below, "Language", "The next words not asked about", "Entries expected", "Gaps they would explain in 1,000 sentences", "The same, for each 100 words"),
    "left-out": (_left_out, "Language", "Words with a gap", "Under 3 gaps", "Under 15 in 100", "Names", "Grammar words, doubles", "Expressions and others added", "On the list"),
    "collections": (_collections, "Language", "Collections, and the pairs in each", "Pairs read")}


def table(r, pos, named, inner, line):
    if len(pos) != 1 or pos[0] not in TABLES:
        r.ctx.warn("written-table: no table called %s" % " ".join(repr(p) for p in pos), line=line)
        return ""
    row, head = TABLES[pos[0]][0], TABLES[pos[0]][1:]
    left = {0, 1} if pos[0] == "collections" else {0}
    lines = ["| %s |" % " | ".join(head), "|%s|" % "|".join("---" if i in left else "---:" for i in range(len(head)))]
    lines += ["| %s |" % " | ".join(c) for c in map(row, figures()["languages"]) if c]
    if len(lines) == 2:
        r.ctx.warn("written-table: nothing to put in %s" % pos[0], line=line)
    return r.render_fragment("\n".join(lines), line)


# ------------------------------------------------------------------ the curves
W, H, LEFT, RIGHT, TOP, FOOT = 250, 150, 30, 12, 12, 24


def _curve(x, top):
    done, ahead = x["done"], x["ahead"]
    ahead = ahead + [[x["listed"], ahead[-1][1]]]           # (a handful the state keeps no gaps of: nothing supposed of them)
    last = float(ahead[-1][0])
    px = lambda v: round(LEFT + v / last * (W - LEFT - RIGHT), 1)
    py = lambda v: round(H - FOOT - v / top * (H - FOOT - TOP), 1)
    path = lambda ps: "M" + " L".join("%s %s" % (px(a), py(b)) for a, b in ps)
    here, end, out = done[-1], ahead[-1], []
    for v in range(0, int(round(100 * top)) + 1, 10):
        out.append('<line class="grid" x1="%s" x2="%s" y1="%s" y2="%s"/><text class="tick" x="%s" y="%s" text-anchor="end">%d%%</text>'
                   % (LEFT, W - RIGHT, py(v / 100), py(v / 100), LEFT - 5, py(v / 100) + 3.5, v))
    # the line between what is worth asking and what is not: after the words above it, asked or not
    if not x["list_ends_above_the_ruler"]:
        ruler = px(here[0] + x["missing"]["heads"] if x["missing"]["heads"] else x["ruler"]["rank"])
        out.append('<line class="ruler" x1="%s" x2="%s" y1="%s" y2="%s"/>' % (ruler, ruler, TOP - 6, H - FOOT))
    out.append('<path class="ahead" d="%s"/><path class="done" d="%s"/>' % (path(ahead), path(done)))
    out.append('<circle class="here" cx="%s" cy="%s" r="4"/>' % (px(here[0]), py(here[1])))
    near = px(here[0]) > W - RIGHT - 45                 # the two numbers would meet: the end's alone is left to the table
    out.append('<text class="num" x="%s" y="%s" text-anchor="%s">%s</text>' % (
        px(here[0]) + (0 if near else 3), py(here[1]) + 17, "end" if near else "start", pc(here[1])))
    if not near:
        out.append('<text class="dim" x="%s" y="%s" text-anchor="end">%s</text>' % (W - RIGHT, py(end[1]) - 6, pc(end[1])))
    out.append('<text class="tick" x="%s" y="%s">0</text><text class="tick" x="%s" y="%s" text-anchor="end">%s words</text>' % (
        LEFT, H - 9, W - RIGHT, H - 9, n(last)))
    strips = 16
    for i in range(strips):                              # what the pointer reads, a strip at a time
        at = last * (i + 1) / strips
        ps = done if at <= here[0] else ahead
        v = next((b for a, b in ps if a >= at), ps[-1][1])
        out.append('<rect class="hit" x="%s" y="%s" width="%s" height="%s"><title>After %s words: %s explained%s</title></rect>' % (
            px(at - last / strips), TOP, round((W - LEFT - RIGHT) / strips, 1), H - FOOT - TOP, n(at), pc(v),
            "" if ps is done else " (a forecast)"))
    say = "%s: after the %s words asked, %s of the gaps are explained; asking all %s would bring it to about %s." % (
        x["language"], n(here[0]), pc(here[1]), n(last), pc(end[1]))
    return '<figure><figcaption>%s</figcaption><svg viewBox="0 0 %d %d" role="img" aria-label="%s">%s</svg></figure>' % (
        esc(x["language"]), W, H, esc(say), "".join(out))


def chart(r, pos, named, inner, line):
    L = figures()["languages"]
    top = -(-max(x["ahead"][-1][1] for x in L) // .1) / 10      # one scale for all, up to the next ten in a hundred
    key = ('<svg viewBox="0 0 26 10" aria-hidden="true"><path class="%s" d="M1 5 L25 5"/></svg>',
           '<svg viewBox="0 0 10 14" aria-hidden="true"><line class="ruler" x1="5" x2="5" y1="0" y2="14"/></svg>')
    return ('<div class="g-curves"><p class="g-curves-key"><span>%s explained by the entries of today;</span>'
            '<span>%s forecast, if the model were asked about the rest;</span><span>%s the line: a word further right is missed less than '
            'once in %s sentences</span></p><div class="g-curves-all">%s</div></div>'
            % (key[0] % "done", key[0] % "ahead", key[1], n(1000 / L[0]["ruler"]["per_1000"]), "".join(_curve(x, top) for x in L)))
